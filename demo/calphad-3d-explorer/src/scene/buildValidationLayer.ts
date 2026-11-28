import * as THREE from 'three';
import { VERTEX_A, VERTEX_B, VERTEX_C, tempToY } from '../calphad/solver';
import { CalphadSystem } from '../calphad/types';
import { ModelCard, ReportRow, ValidationReport } from '../calphad/validation';
import { RowPoints, gapLength, qualitativeIntervals, rowPoints, sameElements } from '../calphad/validationGeometry';
import { createLabelSprite } from './textures';

export const STATE_COLOR: Record<ReportRow['state'], number> = {
  pass: 0x34d399,
  fail: 0xfb7185,
  not_evaluable: 0x94a3b8,
  error: 0xfbbf24,
};

export interface ValidationAssembly {
  root: THREE.Group;
  markersGroup: THREE.Group;
  gapsGroup: THREE.Group;
  rangeGroup: THREE.Group;
  /** Marker meshes that can be hovered; userData.validationRow holds the report row. */
  pickTargets: THREE.Object3D[];
  /** Rows drawn, rows skipped (elements differ from the system or no usable position), shaded intervals. */
  stats: { drawn: number; skipped: number; intervals: number };
  dispose: () => void;
}

const MIN_GAP = 0.03; // scene units: smaller gaps are not drawn as glyphs

export function buildValidationLayer(
  system: CalphadSystem,
  reports: ValidationReport[],
  card: ModelCard | null,
): ValidationAssembly {
  const root = new THREE.Group();
  root.name = 'ValidationLayer';
  const markersGroup = new THREE.Group();
  const gapsGroup = new THREE.Group();
  const rangeGroup = new THREE.Group();
  root.add(markersGroup, gapsGroup, rangeGroup);

  const geometries: THREE.BufferGeometry[] = [];
  const materials: THREE.Material[] = [];
  const textures: THREE.Texture[] = [];
  const geo = <T extends THREE.BufferGeometry>(g: T): T => (geometries.push(g), g);
  const mat = <T extends THREE.Material>(m: T): T => (materials.push(m), m);

  const sphereGeo = geo(new THREE.SphereGeometry(0.095, 16, 12));
  const octaGeo = geo(new THREE.OctahedronGeometry(0.125, 0));
  const boxGeo = geo(new THREE.BoxGeometry(0.14, 0.14, 0.14));
  const coneGeo = geo(new THREE.ConeGeometry(0.045, 0.12, 12));
  const cylGeo = geo(new THREE.CylinderGeometry(0.011, 0.011, 1, 8));
  const markerMat: Record<string, THREE.MeshStandardMaterial> = {};
  const lineMat: Record<string, THREE.MeshBasicMaterial> = {};
  const stateMaterial = (state: ReportRow['state']) =>
    (markerMat[state] ??= mat(
      new THREE.MeshStandardMaterial({
        color: STATE_COLOR[state],
        emissive: STATE_COLOR[state],
        emissiveIntensity: 0.35,
        metalness: 0.2,
        roughness: 0.4,
        // annotations stay visible through the surfaces, with their own colours (no tone mapping)
        toneMapped: false,
        depthTest: false,
        transparent: true,
        opacity: 0.95,
      }),
    ));
  const stateLine = (state: ReportRow['state']) =>
    (lineMat[state] ??= mat(new THREE.MeshBasicMaterial({ color: STATE_COLOR[state], depthTest: false, transparent: true, opacity: 0.9, toneMapped: false })));

  const pickTargets: THREE.Object3D[] = [];
  let drawn = 0;
  let skipped = 0;
  const up = new THREE.Vector3(0, 1, 0);

  const markerFor = (p: RowPoints) => (p.kind === 'phase' ? sphereGeo : p.kind === 'edge' ? octaGeo : boxGeo);

  for (const report of reports) {
    if (!sameElements(system, report.elements)) {
      skipped += report.rows.length;
      continue;
    }
    for (const row of report.rows) {
      const pts = rowPoints(row, system);
      if (!pts) {
        skipped += 1;
        continue;
      }
      drawn += 1;
      // reference marker: shape = kind of quantity, colour = state
      const m = new THREE.Mesh(markerFor(pts), stateMaterial(row.state));
      m.position.set(...pts.ref);
      m.userData.validationRow = row;
      m.renderOrder = 10;
      markersGroup.add(m);
      pickTargets.push(m);
      // gap glyph: line from the reference to the model value, arrow head at the model end
      if (pts.model && gapLength(pts) >= MIN_GAP) {
        const a = new THREE.Vector3(...pts.ref);
        const b = new THREE.Vector3(...pts.model);
        const dir = b.clone().sub(a);
        const len = dir.length();
        const seg = new THREE.Mesh(cylGeo, stateLine(row.state));
        seg.scale.set(1, len, 1);
        seg.position.copy(a).addScaledVector(dir, 0.5);
        seg.quaternion.setFromUnitVectors(up, dir.clone().normalize());
        seg.renderOrder = 9;
        gapsGroup.add(seg);
        const head = new THREE.Mesh(coneGeo, stateLine(row.state));
        head.position.copy(b);
        head.quaternion.setFromUnitVectors(up, dir.clone().normalize());
        head.renderOrder = 9;
        gapsGroup.add(head);
        // the arrow head is hoverable too (it carries the model value)
        head.userData.validationRow = row;
        pickTargets.push(head);
      }
    }
  }

  // qualitative range: translucent slab(s) of the prism where the model card says the description is only qualitative
  const intervals = card
    ? qualitativeIntervals(system, card.validity.qualitative_min_K, card.validity.qualitative_max_K)
    : [];
  const slabMat = mat(
    new THREE.MeshBasicMaterial({
      color: 0xf59e0b,
      transparent: true,
      opacity: 0.085,
      side: THREE.DoubleSide,
      depthWrite: false,
    }),
  );
  const edgeMat = mat(new THREE.LineBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.8 }));
  for (const [t0, t1] of intervals) {
    const y0 = tempToY(t0, system.tempMinK, system.tempMaxK);
    const y1 = tempToY(t1, system.tempMinK, system.tempMaxK);
    const V = [VERTEX_A, VERTEX_B, VERTEX_C];
    const pos: number[] = [];
    const tri = (a: number[], b: number[], c: number[]) => pos.push(...a, ...b, ...c);
    const bot = V.map((v) => [v[0], y0, v[1]]);
    const top = V.map((v) => [v[0], y1, v[1]]);
    tri(bot[0], bot[1], bot[2]);
    tri(top[0], top[1], top[2]);
    for (let i = 0; i < 3; i++) {
      const j = (i + 1) % 3;
      tri(bot[i], bot[j], top[j]);
      tri(bot[i], top[j], top[i]);
    }
    const g = geo(new THREE.BufferGeometry());
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    const slab = new THREE.Mesh(g, slabMat);
    slab.renderOrder = 5;
    rangeGroup.add(slab);
    // the boundary of the range of use (the edge that is not the end of the diagram) as an outlined triangle
    const boundaryY = t0 <= system.tempMinK + 1e-9 ? y1 : y0;
    const outline = geo(
      new THREE.BufferGeometry().setFromPoints([...V, V[0]].map((v) => new THREE.Vector3(v[0], boundaryY, v[1]))),
    );
    rangeGroup.add(new THREE.Line(outline, edgeMat));
    const boundaryK = t0 <= system.tempMinK + 1e-9 ? t1 : t0;
    const label = createLabelSprite(
      `${t0 <= system.tempMinK + 1e-9 ? 'Up to' : 'Above'} ${Math.round(boundaryK)} K`,
      `qualitative · ${Math.round(boundaryK - 273.15)} °C`,
      '#F59E0B',
      0.62,
    );
    label.position.set(VERTEX_A[0] - 0.3, boundaryY + 0.14, VERTEX_A[1] + 0.2);
    mat(label.material);
    if (label.material.map) textures.push(label.material.map);
    rangeGroup.add(label);
  }

  markersGroup.visible = false;
  gapsGroup.visible = false;
  rangeGroup.visible = false;

  return {
    root,
    markersGroup,
    gapsGroup,
    rangeGroup,
    pickTargets,
    stats: { drawn, skipped, intervals: intervals.length },
    dispose: () => {
      geometries.forEach((g) => g.dispose());
      materials.forEach((m) => m.dispose());
      textures.forEach((t) => t.dispose());
    },
  };
}
