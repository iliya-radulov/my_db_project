SET search_path TO alloy_lab;
-- 013: the funnel prediction record (Step B2): funnel_predictions, funnel_outcomes, v_funnel_outcomes, v_funnel_pending.
-- A funnel_predictions row is one frozen, immutable prediction (the Gate 1-4 values plus the full Track B payload).
-- It is a standalone record: no foreign key to samples / compositions / literature_sources, none to the CALPHAD run tables.
-- The hash is computed in Python (stage_five/funnel_freeze.py); this file only VERIFIES it, and never hashes JSONB.
-- Safe to re-run (IF NOT EXISTS / CREATE OR REPLACE / DROP TRIGGER IF EXISTS). Touches no existing table, view or migration
-- (migrations 009-012 included). Apply it first on a scratch schema (replace the schema in the first line);
-- it is not meant for the real schema before review.
-- The file has no percent sign on purpose (a client that formats parameters would otherwise misread it).

-- ------------------------------------------------------------------------------------------------ funnel_predictions
CREATE TABLE IF NOT EXISTS funnel_predictions (
    id                        SERIAL PRIMARY KEY,
    created_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    contract_version          TEXT NOT NULL,
    is_retrospective          BOOLEAN NOT NULL DEFAULT false,
    ledger_entry_id           TEXT,
    formula_input             TEXT NOT NULL,
    system_key                TEXT,
    composition_at_frac       JSONB NOT NULL,
    gate1_verdict             TEXT,
    gate2_tier                TEXT,
    gate3_mode                TEXT,
    gate3_verdict             TEXT,
    gate3_calphad_run_id      INTEGER,
    gate4_domain_status       TEXT NOT NULL,
    gate4_nn_distance         DOUBLE PRECISION,
    gate4_pred_tc_k           DOUBLE PRECISION,
    gate4_pred_abs_ds_j_kg_k  DOUBLE PRECISION,
    gate4_field_t             DOUBLE PRECISION,
    payload_canonical         TEXT NOT NULL,
    payload_json              JSONB NOT NULL,
    payload_sha256            TEXT NOT NULL,
    notes                     TEXT,
    CONSTRAINT funnel_predictions_contract_version_not_blank
        CHECK (length(btrim(contract_version)) > 0),
    CONSTRAINT funnel_predictions_gate4_domain_status_valid
        CHECK (gate4_domain_status IN ('in_family', 'borderline_domain', 'out_of_domain', 'not_run')),
    CONSTRAINT funnel_predictions_numbers_only_in_domain
        CHECK ((gate4_domain_status IN ('in_family', 'borderline_domain'))
               OR (gate4_pred_tc_k IS NULL AND gate4_pred_abs_ds_j_kg_k IS NULL AND gate4_field_t IS NULL)),
    CONSTRAINT funnel_predictions_field_paired_with_ds
        CHECK ((gate4_pred_abs_ds_j_kg_k IS NULL) = (gate4_field_t IS NULL)),
    CONSTRAINT funnel_predictions_field_positive
        CHECK (gate4_field_t IS NULL OR gate4_field_t > 0),
    CONSTRAINT funnel_predictions_payload_sha256_matches
        CHECK (payload_sha256 = encode(sha256(convert_to(payload_canonical, 'UTF8')), 'hex')),
    CONSTRAINT funnel_predictions_payload_json_matches
        CHECK (payload_json = payload_canonical::jsonb)
);

-- plain indexes only: the same payload may legitimately be frozen twice (an identical rerun gives an identical hash)
CREATE INDEX IF NOT EXISTS idx_funnel_predictions_payload_sha256 ON funnel_predictions(payload_sha256);
CREATE INDEX IF NOT EXISTS idx_funnel_predictions_created_at ON funnel_predictions(created_at);

COMMENT ON TABLE funnel_predictions IS
    'Frozen, immutable funnel predictions (Gate 1-4 values and the full Track B payload). No UPDATE, DELETE or TRUNCATE.';
COMMENT ON COLUMN funnel_predictions.created_at IS 'The only freeze time. The payload carries no timestamp.';
COMMENT ON COLUMN funnel_predictions.contract_version IS 'Free text (for example 1.1 or 2.1); only checked to be non-blank.';
COMMENT ON COLUMN funnel_predictions.is_retrospective IS 'True when the prediction was made after the outcome was known.';
COMMENT ON COLUMN funnel_predictions.ledger_entry_id IS 'Free text, no foreign key (no ledger table exists).';
COMMENT ON COLUMN funnel_predictions.composition_at_frac IS 'True atomic fractions, element to fraction, summing to 1.';
COMMENT ON COLUMN funnel_predictions.gate3_calphad_run_id IS 'CALPHAD run id as plain integer, no foreign key (an FK would block deleting runs).';
COMMENT ON COLUMN funnel_predictions.gate4_domain_status IS 'Track B domain status; predictions exist only for in_family and borderline_domain.';
COMMENT ON COLUMN funnel_predictions.gate4_nn_distance IS 'Half-L1 distance to the nearest training composition (0 = identical, 1 = disjoint).';
COMMENT ON COLUMN funnel_predictions.gate4_pred_tc_k IS 'Primary Tc prediction, K.';
COMMENT ON COLUMN funnel_predictions.gate4_pred_abs_ds_j_kg_k IS 'Primary |dS| prediction, J/(kg K); NULL when no valid field was given.';
COMMENT ON COLUMN funnel_predictions.gate4_field_t IS 'Field the |dS| prediction belongs to, T.';
COMMENT ON COLUMN funnel_predictions.payload_canonical IS 'The exact canonical text that was hashed (computed in Python).';
COMMENT ON COLUMN funnel_predictions.payload_json IS 'The same text as JSONB, for querying.';
COMMENT ON COLUMN funnel_predictions.payload_sha256 IS 'Hex sha256 of the UTF-8 bytes of payload_canonical, computed in Python and verified by a CHECK.';

-- ------------------------------------------------------------------------------------------------ immutability
-- One function for both tables. It runs BEFORE every UPDATE or DELETE of a row and BEFORE every TRUNCATE.
-- (A trigger is not a privilege: a superuser can still disable it or drop the table.)
CREATE OR REPLACE FUNCTION funnel_refuse_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION USING
        MESSAGE = TG_OP || ' on ' || TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME || ' is refused: the record is immutable',
        ERRCODE = 'restrict_violation';
END;
$$;

DROP TRIGGER IF EXISTS trg_funnel_predictions_immutable ON funnel_predictions;
CREATE TRIGGER trg_funnel_predictions_immutable
    BEFORE UPDATE OR DELETE ON funnel_predictions
    FOR EACH ROW EXECUTE FUNCTION funnel_refuse_change();

DROP TRIGGER IF EXISTS trg_funnel_predictions_no_truncate ON funnel_predictions;
CREATE TRIGGER trg_funnel_predictions_no_truncate
    BEFORE TRUNCATE ON funnel_predictions
    FOR EACH STATEMENT EXECUTE FUNCTION funnel_refuse_change();

-- ------------------------------------------------------------------------------------------------ funnel_outcomes
-- Several outcomes per prediction are allowed (different papers, different fields).
CREATE TABLE IF NOT EXISTS funnel_outcomes (
    id                         SERIAL PRIMARY KEY,
    created_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
    prediction_id              INTEGER NOT NULL REFERENCES funnel_predictions(id),
    measured_composition_frac  JSONB,
    measured_tc_k              DOUBLE PRECISION,
    measured_abs_ds_j_kg_k     DOUBLE PRECISION,
    measured_field_t           DOUBLE PRECISION,
    source                     TEXT NOT NULL,
    notes                      TEXT,
    CONSTRAINT funnel_outcomes_field_paired_with_ds
        CHECK ((measured_abs_ds_j_kg_k IS NULL) = (measured_field_t IS NULL)),
    CONSTRAINT funnel_outcomes_field_positive
        CHECK (measured_field_t IS NULL OR measured_field_t > 0)
);

CREATE INDEX IF NOT EXISTS idx_funnel_outcomes_prediction_id ON funnel_outcomes(prediction_id);

COMMENT ON TABLE funnel_outcomes IS 'Measured outcomes of frozen predictions (immutable). No UPDATE, DELETE or TRUNCATE.';
COMMENT ON COLUMN funnel_outcomes.measured_composition_frac IS 'True atomic fractions, summing to 1; NULL if the source does not report it.';
COMMENT ON COLUMN funnel_outcomes.measured_tc_k IS 'Measured transition temperature, K.';
COMMENT ON COLUMN funnel_outcomes.measured_abs_ds_j_kg_k IS 'Measured |dS|, J/(kg K), at measured_field_t.';
COMMENT ON COLUMN funnel_outcomes.measured_field_t IS 'Field of the measured |dS|, T.';
COMMENT ON COLUMN funnel_outcomes.source IS 'DOI or a description of where the measurement comes from.';

DROP TRIGGER IF EXISTS trg_funnel_outcomes_immutable ON funnel_outcomes;
CREATE TRIGGER trg_funnel_outcomes_immutable
    BEFORE UPDATE OR DELETE ON funnel_outcomes
    FOR EACH ROW EXECUTE FUNCTION funnel_refuse_change();

DROP TRIGGER IF EXISTS trg_funnel_outcomes_no_truncate ON funnel_outcomes;
CREATE TRIGGER trg_funnel_outcomes_no_truncate
    BEFORE TRUNCATE ON funnel_outcomes
    FOR EACH STATEMENT EXECUTE FUNCTION funnel_refuse_change();

-- ------------------------------------------------------------------------------------------------ views
-- One row per outcome, joined to its prediction. Errors are predicted minus measured.
--   tc_error_k           NULL if either Tc is missing.
--   ds_field_match       true only if both fields are set and differ by at most 1e-6 T (never NULL).
--   abs_ds_error_j_kg_k  only when ds_field_match is true, else NULL (a |dS| at another field is not comparable).
--   composition_drift    0.5 * sum over the union of elements of |a_k - b_k| (a missing element counts as 0) between
--                        composition_at_frac and measured_composition_frac; NULL if the measured composition is NULL
--                        (or if either value is not a JSON object, so that one odd row cannot break the view).
CREATE OR REPLACE VIEW v_funnel_outcomes AS
WITH j AS (
    SELECT o.id                         AS outcome_id,
           o.prediction_id,
           p.ledger_entry_id,
           p.contract_version,
           p.is_retrospective,
           p.gate4_domain_status,
           p.gate4_pred_tc_k,
           o.measured_tc_k,
           p.gate4_pred_abs_ds_j_kg_k,
           o.measured_abs_ds_j_kg_k,
           p.gate4_field_t,
           o.measured_field_t,
           (p.gate4_field_t IS NOT NULL AND o.measured_field_t IS NOT NULL
            AND abs(p.gate4_field_t - o.measured_field_t) <= 0.000001) AS ds_field_match,
           p.composition_at_frac,
           o.measured_composition_frac,
           o.created_at                 AS outcome_created_at
    FROM funnel_outcomes o
    JOIN funnel_predictions p ON p.id = o.prediction_id
)
SELECT j.outcome_id,
       j.prediction_id,
       j.ledger_entry_id,
       j.contract_version,
       j.is_retrospective,
       j.gate4_domain_status,
       j.gate4_pred_tc_k,
       j.measured_tc_k,
       j.gate4_pred_tc_k - j.measured_tc_k AS tc_error_k,
       j.gate4_field_t,
       j.measured_field_t,
       j.ds_field_match,
       j.gate4_pred_abs_ds_j_kg_k,
       j.measured_abs_ds_j_kg_k,
       CASE WHEN j.ds_field_match
            THEN j.gate4_pred_abs_ds_j_kg_k - j.measured_abs_ds_j_kg_k
       END AS abs_ds_error_j_kg_k,
       CASE WHEN jsonb_typeof(j.composition_at_frac) = 'object'
                 AND jsonb_typeof(j.measured_composition_frac) = 'object'
            THEN (SELECT 0.5 * sum(abs(coalesce(a.v, 0) - coalesce(b.v, 0)))
                  FROM (SELECT e.key AS k,
                               CASE WHEN jsonb_typeof(e.value) = 'number' THEN (e.value #>> '{}')::double precision END AS v
                        FROM jsonb_each(CASE WHEN jsonb_typeof(j.composition_at_frac) = 'object'
                                             THEN j.composition_at_frac ELSE '{}'::jsonb END) e) a
                  FULL JOIN
                       (SELECT e.key AS k,
                               CASE WHEN jsonb_typeof(e.value) = 'number' THEN (e.value #>> '{}')::double precision END AS v
                        FROM jsonb_each(CASE WHEN jsonb_typeof(j.measured_composition_frac) = 'object'
                                             THEN j.measured_composition_frac ELSE '{}'::jsonb END) e) b
                  ON a.k = b.k)
       END AS composition_drift,
       j.outcome_created_at
FROM j;

-- Predictions that no outcome refers to yet.
CREATE OR REPLACE VIEW v_funnel_pending AS
SELECT p.id AS prediction_id,
       p.created_at,
       p.contract_version,
       p.is_retrospective,
       p.ledger_entry_id,
       p.formula_input,
       p.system_key,
       p.gate4_domain_status,
       p.gate4_pred_tc_k,
       p.gate4_pred_abs_ds_j_kg_k,
       p.gate4_field_t
FROM funnel_predictions p
WHERE NOT EXISTS (SELECT 1 FROM funnel_outcomes o WHERE o.prediction_id = p.id);
