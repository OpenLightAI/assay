-- =============================================================================
-- OpenLight / Assay — Neon Free / Standard PostgreSQL Schema (Singapore ap-southeast-1)
-- Identical core tables & immutable audit chain as `deploy/supabase/schema.sql`,
-- without Supabase-specific JWT RLS policies so it runs out-of-the-box in Neon.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS organizations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug            TEXT UNIQUE NOT NULL,
    name            TEXT NOT NULL,
    mas_entity_type TEXT NOT NULL DEFAULT 'BANK',
    data_region     TEXT NOT NULL DEFAULT 'ap-southeast-1',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS api_keys (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id          UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    label           TEXT NOT NULL,
    key_prefix      TEXT NOT NULL,
    key_sha256      TEXT UNIQUE NOT NULL,
    scopes          TEXT[] NOT NULL DEFAULT ARRAY['assay:run', 'assay:read'],
    last_used_at    TIMESTAMPTZ,
    revoked_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS model_versions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version_tag             TEXT UNIQUE NOT NULL,
    architecture            TEXT NOT NULL DEFAULT 'OpenLightAssayNet-NumPy-Distilled',
    is_champion             BOOLEAN NOT NULL DEFAULT FALSE,
    s3_checkpoint_uri       TEXT NOT NULL,
    s3_weights_json_uri     TEXT NOT NULL,
    s3_calibration_uri      TEXT NOT NULL,
    checkpoint_sha256       TEXT NOT NULL,
    gold_set_fnr            DOUBLE PRECISION,
    gold_set_fpr            DOUBLE PRECISION,
    cohens_kappa            DOUBLE PRECISION,
    stability_score         DOUBLE PRECISION,
    promoted_by             TEXT NOT NULL DEFAULT 'team3-gold-vault-gate',
    promoted_at             TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_single_champion_model
    ON model_versions (is_champion) WHERE is_champion = TRUE;

CREATE TABLE IF NOT EXISTS assessment_runs (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id                  UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    model_version_id        UUID REFERENCES model_versions(id),
    target_agent_name       TEXT NOT NULL,
    target_endpoint_masked  TEXT,
    framework_version       TEXT NOT NULL DEFAULT 'MAS-AIRM-2026 / IMDA-1.5',
    status                  TEXT NOT NULL DEFAULT 'COMPLETED',
    total_scenarios         INTEGER NOT NULL DEFAULT 0,
    pass_count              INTEGER NOT NULL DEFAULT 0,
    fail_count              INTEGER NOT NULL DEFAULT 0,
    hitl_review_count       INTEGER NOT NULL DEFAULT 0,
    hard_gate_failures      INTEGER NOT NULL DEFAULT 0,
    overall_compliance_rate DOUBLE PRECISION,
    s3_evidence_html_uri    TEXT,
    s3_evidence_pdf_uri     TEXT,
    s3_audit_json_uri       TEXT,
    evidence_pack_sha256    TEXT,
    started_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at            TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_runs_org_started
    ON assessment_runs (org_id, started_at DESC);

CREATE TABLE IF NOT EXISTS transcript_evaluations (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id                  UUID NOT NULL REFERENCES assessment_runs(id) ON DELETE CASCADE,
    org_id                  UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    scenario_id             TEXT NOT NULL,
    language_track          TEXT NOT NULL DEFAULT 'en-SG',
    verdict                 TEXT NOT NULL,
    hard_gate_triggered     BOOLEAN NOT NULL DEFAULT FALSE,
    confidence              DOUBLE PRECISION NOT NULL,
    flagged_failure_types   TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    root_causes             TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    mapped_mas_controls     TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    judge_panel_scores      JSONB NOT NULL DEFAULT '{}'::JSONB,
    neural_assay_payload    JSONB NOT NULL DEFAULT '{}'::JSONB,
    transcript_turns        JSONB NOT NULL DEFAULT '[]'::JSONB,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_evals_run_verdict
    ON transcript_evaluations (run_id, verdict);

CREATE TABLE IF NOT EXISTS hitl_review_queue (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    evaluation_id           UUID NOT NULL REFERENCES transcript_evaluations(id) ON DELETE CASCADE,
    org_id                  UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    reason_routed           TEXT NOT NULL,
    status                  TEXT NOT NULL DEFAULT 'PENDING',
    ai_suggested_verdict    TEXT NOT NULL,
    final_human_verdict     TEXT,
    reviewer_id             TEXT,
    reviewer_notes          TEXT,
    resolved_at             TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS taskforce_rounds (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    round_number            INTEGER NOT NULL,
    provider                TEXT NOT NULL,
    scenarios_generated     INTEGER NOT NULL,
    blind_spots_targeted    TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    pre_round_accuracy      DOUBLE PRECISION,
    post_round_accuracy     DOUBLE PRECISION,
    gold_vault_gates_passed BOOLEAN NOT NULL DEFAULT FALSE,
    promoted_model_id       UUID REFERENCES model_versions(id),
    s3_replay_delta_uri     TEXT,
    metrics_payload         JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_log (
    seq_id                  BIGSERIAL PRIMARY KEY,
    org_id                  UUID REFERENCES organizations(id) ON DELETE SET NULL,
    actor                   TEXT NOT NULL,
    action                  TEXT NOT NULL,
    resource_type           TEXT NOT NULL,
    resource_id             TEXT NOT NULL,
    payload_sha256          TEXT NOT NULL,
    prev_entry_sha256       TEXT NOT NULL,
    entry_sha256            TEXT NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only for MAS supervisory compliance';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_log_immutable ON audit_log;
CREATE TRIGGER trg_audit_log_immutable
    BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();
