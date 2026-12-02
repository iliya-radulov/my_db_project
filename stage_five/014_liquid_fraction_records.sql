SET search_path TO alloy_lab;
-- 014: the hashed liquid-fraction records in the database (Step C5): liquid_fraction_records, liquid_fraction_points,
-- v_liquid_fraction_summary.
-- The JSON files in stage_five/records/ stay the source of truth (liquid_fraction_*.json, made by liquid_fraction.py); this is a
-- VERIFIED COPY. A liquid_fraction_records row is one record file (immutable); a liquid_fraction_points row is one combination at one
-- temperature of that record (immutable).
-- The hash is computed in Python (stage_five/funnel_freeze.py canonicalizer, loader stage_five/liquid_fraction_load.py); this file only
-- VERIFIES it with a CHECK, and never hashes JSONB. Same discipline as migration 013.
-- Safe to re-run (IF NOT EXISTS / CREATE OR REPLACE / DROP TRIGGER IF EXISTS). Touches no existing table, view or migration (009-013
-- included); it creates its own refuse function, so it does not depend on 013. Apply it first on a scratch schema (replace the schema
-- in the first line); it is not meant for the real schema before review.
-- The file has no percent sign on purpose (a client that formats parameters would otherwise misread it).

-- ------------------------------------------------------------------------------------------------ immutability function
-- Runs BEFORE every UPDATE or DELETE of a row and BEFORE every TRUNCATE of the two tables below.
-- (A trigger is not a privilege: a superuser can still disable it or drop the table.)
CREATE OR REPLACE FUNCTION liquid_fraction_refuse_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION USING
        MESSAGE = TG_OP || ' on ' || TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME || ' is refused: the record is immutable',
        ERRCODE = 'restrict_violation';
END;
$$;

-- ------------------------------------------------------------------------------------------------ liquid_fraction_records
CREATE TABLE IF NOT EXISTS liquid_fraction_records (
    id                      SERIAL PRIMARY KEY,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    record_file             TEXT NOT NULL,
    system_key              TEXT,
    spec_sha256             TEXT NOT NULL,
    report_sha256           TEXT,
    composition_mode        TEXT NOT NULL,
    target_composition      JSONB NOT NULL,
    evaluation_composition  JSONB NOT NULL,
    allow_fallback          BOOLEAN NOT NULL,
    n_combinations          INTEGER NOT NULL,
    n_fallback              INTEGER NOT NULL,
    dropped_phases          JSONB,
    payload_canonical       TEXT NOT NULL,
    payload_json            JSONB NOT NULL,
    payload_sha256          TEXT NOT NULL,
    CONSTRAINT liquid_fraction_records_composition_mode_valid
        CHECK (composition_mode IN ('target', 'override')),
    CONSTRAINT liquid_fraction_records_n_combinations_positive
        CHECK (n_combinations > 0),
    CONSTRAINT liquid_fraction_records_n_fallback_not_negative
        CHECK (n_fallback >= 0),
    CONSTRAINT liquid_fraction_records_payload_sha256_format
        CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
    CONSTRAINT liquid_fraction_records_payload_sha256_matches
        CHECK (payload_sha256 = encode(sha256(convert_to(payload_canonical, 'UTF8')), 'hex')),
    CONSTRAINT liquid_fraction_records_payload_json_matches
        CHECK (payload_json = payload_canonical::jsonb),
    CONSTRAINT liquid_fraction_records_payload_sha256_unique
        UNIQUE (payload_sha256)
);

CREATE INDEX IF NOT EXISTS idx_liquid_fraction_records_spec ON liquid_fraction_records(spec_sha256);

COMMENT ON TABLE liquid_fraction_records IS
    'Verified copy of a hashed liquid-fraction record file (stage_five/records/liquid_fraction_*.json); the file is the source of truth. No UPDATE, DELETE or TRUNCATE.';
COMMENT ON COLUMN liquid_fraction_records.created_at IS 'Load time only. The payload carries no timestamp.';
COMMENT ON COLUMN liquid_fraction_records.record_file IS 'File name only, no path.';
COMMENT ON COLUMN liquid_fraction_records.system_key IS 'Element system, derived by the loader from the target composition (sorted symbols, for example Fe-La-Si).';
COMMENT ON COLUMN liquid_fraction_records.spec_sha256 IS 'spec_sha256 of the ensemble report the survivors come from (equals ensemble.spec_sha256 of a screen bundle).';
COMMENT ON COLUMN liquid_fraction_records.composition_mode IS 'target: evaluated at the report target composition (payload has no composition_mode key); override: at evaluation_composition (a prototype).';
COMMENT ON COLUMN liquid_fraction_records.evaluation_composition IS 'Composition the fractions belong to; equal to target_composition when composition_mode is target.';
COMMENT ON COLUMN liquid_fraction_records.n_combinations IS 'Number of combinations (survivors) in the record.';
COMMENT ON COLUMN liquid_fraction_records.n_fallback IS 'Number of COMBINATIONS that used the leave-one-phase-out fallback at one or more temperatures (the record key combos_with_fallback).';
COMMENT ON COLUMN liquid_fraction_records.dropped_phases IS 'Phase name to number of points computed without it (the record key dropped_phases).';
COMMENT ON COLUMN liquid_fraction_records.payload_canonical IS 'The exact canonical text that was hashed (computed in Python).';
COMMENT ON COLUMN liquid_fraction_records.payload_json IS 'The same text as JSONB, for querying.';
COMMENT ON COLUMN liquid_fraction_records.payload_sha256 IS 'Hex sha256 of the UTF-8 bytes of payload_canonical, computed in Python and verified by a CHECK; unique, which makes loading idempotent.';

DROP TRIGGER IF EXISTS trg_liquid_fraction_records_immutable ON liquid_fraction_records;
CREATE TRIGGER trg_liquid_fraction_records_immutable
    BEFORE UPDATE OR DELETE ON liquid_fraction_records
    FOR EACH ROW EXECUTE FUNCTION liquid_fraction_refuse_change();

DROP TRIGGER IF EXISTS trg_liquid_fraction_records_no_truncate ON liquid_fraction_records;
CREATE TRIGGER trg_liquid_fraction_records_no_truncate
    BEFORE TRUNCATE ON liquid_fraction_records
    FOR EACH STATEMENT EXECUTE FUNCTION liquid_fraction_refuse_change();

-- ------------------------------------------------------------------------------------------------ liquid_fraction_points
CREATE TABLE IF NOT EXISTS liquid_fraction_points (
    id                  SERIAL PRIMARY KEY,
    record_id           INTEGER NOT NULL REFERENCES liquid_fraction_records(id),
    combination_label   TEXT NOT NULL,
    temperature_k       DOUBLE PRECISION NOT NULL,
    f_liquid            DOUBLE PRECISION,
    status              TEXT NOT NULL,
    dropped_phase       TEXT,
    CONSTRAINT liquid_fraction_points_f_liquid_in_range
        CHECK (f_liquid IS NULL OR (f_liquid >= 0 AND f_liquid <= 1)),
    CONSTRAINT liquid_fraction_points_unique_point
        UNIQUE (record_id, combination_label, temperature_k)
);

COMMENT ON TABLE liquid_fraction_points IS
    'One combination at one temperature of a liquid-fraction record (immutable). No UPDATE, DELETE or TRUNCATE.';
COMMENT ON COLUMN liquid_fraction_points.combination_label IS 'The record''s own combination identifier (combo_id in the payload), unique within a record.';
COMMENT ON COLUMN liquid_fraction_points.temperature_k IS 'Temperature in K (the payload key, as a number).';
COMMENT ON COLUMN liquid_fraction_points.f_liquid IS 'Liquid fraction 0 to 1 as stored in the record (6 decimals); NULL when the point failed (never 0).';
COMMENT ON COLUMN liquid_fraction_points.status IS 'The record''s own status text of the point (for example ok, fallback, failed_direct); no value list here.';
COMMENT ON COLUMN liquid_fraction_points.dropped_phase IS 'Phase removed by the fallback at this point; NULL otherwise.';

DROP TRIGGER IF EXISTS trg_liquid_fraction_points_immutable ON liquid_fraction_points;
CREATE TRIGGER trg_liquid_fraction_points_immutable
    BEFORE UPDATE OR DELETE ON liquid_fraction_points
    FOR EACH ROW EXECUTE FUNCTION liquid_fraction_refuse_change();

DROP TRIGGER IF EXISTS trg_liquid_fraction_points_no_truncate ON liquid_fraction_points;
CREATE TRIGGER trg_liquid_fraction_points_no_truncate
    BEFORE TRUNCATE ON liquid_fraction_points
    FOR EACH STATEMENT EXECUTE FUNCTION liquid_fraction_refuse_change();

-- ------------------------------------------------------------------------------------------------ view
-- One row per record and temperature, over the stored points.
--   n_evaluated        points with a liquid fraction (not NULL)           (the record's summary n_evaluated)
--   n_null             points without one                                  (the record's summary n_null)
--   median, min, max   over the non-null values; percentile_cont(0.5) of the stored 6-decimal values (the record's summary is
--                      numpy.median of the same values rounded to 6 decimals, so the two agree to 5e-7)
--   n_solid_dominated  points with f_liquid <= 0.50
--   liquid_dominated   median STRICTLY above 0.50 (exactly 0.50 is not): the rule of the display (liquid_display.py) and the
--                      contract solid-state mask f_L <= 0.50; NULL when no point has a fraction
CREATE OR REPLACE VIEW v_liquid_fraction_summary AS
SELECT r.id                AS record_id,
       r.record_file,
       r.system_key,
       r.composition_mode,
       r.n_fallback,
       r.spec_sha256,
       r.payload_sha256,
       p.temperature_k,
       count(p.f_liquid)                                          AS n_evaluated,
       count(*) - count(p.f_liquid)                               AS n_null,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY p.f_liquid)    AS median,
       min(p.f_liquid)                                            AS min,
       max(p.f_liquid)                                            AS max,
       count(*) FILTER (WHERE p.f_liquid <= 0.5)                  AS n_solid_dominated,
       (percentile_cont(0.5) WITHIN GROUP (ORDER BY p.f_liquid) > 0.5) AS liquid_dominated
FROM liquid_fraction_records r
JOIN liquid_fraction_points p ON p.record_id = r.id
GROUP BY r.id, r.record_file, r.system_key, r.composition_mode, r.n_fallback, r.spec_sha256, r.payload_sha256, p.temperature_k;

COMMENT ON VIEW v_liquid_fraction_summary IS
    'Per record and temperature: n_evaluated, n_null, median, min, max, n_solid_dominated, liquid_dominated (median strictly above 0.50).';
