"""
mr_intrinsic.py -- apparent vs intrinsic remanence of one MH loop (Stage 2 paper, §5.2).

The pipeline stores Mr at zero APPLIED field (apparent remanence of the open sample).
The intrinsic remanence is M at zero INTERNAL field:
    H_int[kA/m] = H[Oe]/(4*pi) - N * M[kA/m],   M[kA/m] = (M_emu/mass_g) * density
(the same SI convention as vsm_bhmax.py). On the measured loop this point lies at
H_applied = N*M > 0. Hc is unchanged by the correction (M = 0 there); Mr is not.

Reads a PPMS/DynaCool VSM .dat file directly (section after "[Data]"), keeps the rows
measured near the given temperature, takes the descending branch (from the highest field
down to the lowest) and reads both remanences by linear interpolation.
Check: the apparent Mr printed here should equal the Mr shown by the VSM analyzer.

Usage:
    python mr_intrinsic.py FILE.dat --mass 0.081963 --density 7.63 --N 0.3944 --T 293
"""
import argparse
import csv
import math

import numpy as np


def read_ppms_dat(path):
    with open(path, encoding="latin-1", newline="") as f:
        lines = f.read().splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip().lower() == "[data]") + 1
    rows = list(csv.reader(lines[start:]))
    header, data = rows[0], rows[1:]
    def col(name_part):
        j = next(k for k, h in enumerate(header) if name_part.lower() in h.lower())
        return np.array([float(r[j]) if j < len(r) and r[j].strip() else np.nan for r in data])
    return col("Temperature (K)"), col("Magnetic Field (Oe)"), col("Moment (emu)")


def crossing(x, y):
    """x where y changes sign (first crossing, linear interpolation)."""
    s = np.sign(y)
    i = np.where(s[:-1] * s[1:] <= 0)[0]
    if len(i) == 0:
        return None
    i = i[0]
    if y[i + 1] == y[i]:
        return x[i]
    return x[i] + (x[i + 1] - x[i]) * (0 - y[i]) / (y[i + 1] - y[i])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--mass", type=float, required=True, help="sample mass in g")
    ap.add_argument("--density", type=float, required=True, help="g/cm^3")
    ap.add_argument("--N", type=float, required=True, help="demagnetizing factor (SI)")
    ap.add_argument("--T", type=float, required=True, help="loop temperature in K")
    ap.add_argument("--dT", type=float, default=2.0, help="temperature window, K (default 2)")
    a = ap.parse_args()

    T, H, M = read_ppms_dat(a.file)
    ok = np.isfinite(T) & np.isfinite(H) & np.isfinite(M) & (np.abs(T - a.T) <= a.dT)
    T, H, M = T[ok], H[ok], M[ok]
    if len(H) < 10:
        raise SystemExit(f"only {len(H)} points within {a.dT} K of {a.T} K")
    # descending branch: from the FIRST point near the highest field down to the first
    # point near the lowest field after it (robust to the loop ending a hair higher)
    i_top = int(np.argmax(H >= H.max() - 100))
    i_bot = i_top + int(np.argmax(H[i_top:] <= H[i_top:].min() + 100))
    h, m = H[i_top:i_bot + 1], M[i_top:i_bot + 1]

    m_kAm = (m / a.mass) * a.density
    h_int = h / (4 * math.pi) - a.N * m_kAm
    mr_app = crossing(m, h)                          # M where H_applied = 0
    mr_int = crossing(m, h_int)                      # M where H_internal = 0
    hc = crossing(h, m)                              # H where M = 0 (same either way)
    h_at = crossing(h, h_int)                        # applied field of that point
    print(f"{len(h)} points on the descending branch near {a.T} K "
          f"(from {h[0]:.0f} to {h[-1]:.0f} Oe)")
    print(f"Hc                     {abs(hc):10.1f} Oe   (unchanged by the correction)")
    print(f"Mr apparent  (H_app=0) {mr_app:10.4f} emu  = {mr_app / a.mass:.2f} emu/g")
    print(f"Mr intrinsic (H_int=0) {mr_int:10.4f} emu  = {mr_int / a.mass:.2f} emu/g"
          f"   (read at H_applied = {h_at:.0f} Oe)")
    print(f"apparent is {100 * (1 - mr_app / mr_int):.2f} % below intrinsic")
    j = lambda mm: (mm / a.mass) * a.density * 4 * math.pi * 1e-4
    print(f"as polarisation: Jr apparent {j(mr_app):.4f} T, intrinsic {j(mr_int):.4f} T")


if __name__ == "__main__":
    main()
