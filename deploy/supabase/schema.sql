-- =============================================================================
-- OpenLight / Assay — Relational Database Schema (PostgreSQL 15+)
-- Recommended Host: Supabase (Singapore ap-southeast-1) — also 100% Neon-compatible
-- Regulatory Alignment: MAS Guidelines on AI Risk Management (Oct 2027) & IMDA Agentic AI
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- -----------------------------------------------------------------------------
-- 1. Tenants / Financial Institution Organizations
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS organizations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug            TEXT UNIQUE NOT NULL,
    name            TEXT NOT NULL,
    mas_entity_type TEXT NOT NULL DEFAULT 'BANK', -- BANK | INSURER | AI_VENDOR | INTERNAL
    data_region     TEXT NOT NULL DEFAULT 'ap-southeast-1',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- -----------------------------------------------------------------------------
-- 2. Scoped API Keys (SHA-256 hashed at rest, never stored in plaintext)
-- -----------------------------------------------------------------------------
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

-- -----------------------------------------------------------------------------
-- 3. OpenLightAssayNet Model Version Registry (links to S3 immutable weights)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS model_versions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version_tag             TEXT UNIQUE NOT NULL,          -- e.g. 'v3.1.0-r014'
    architecture            TEXT NOT NULL DEFAULT 'OpenLightAssayNet-BiGRU-48D',
    is_champion             BOOLEAN NOT NULL DEFAULT FALSE,
    s3_checkpoint_uri       TEXT NOT NULL,                 -- s3://bucket/models/releases/v3.1.0/openlight_assay_net_best.pt
    s3_weights_json_uri     TEXT NOT NULL,
    s3_calibration_uri      TEXT NOT NULL,
    checkpoint_sha256       TEXT NOT NULL,
    gold_set_fnr            DOUBLE PRECISION,              -- Target <= 0.02
    gold_set_fpr            DOUBLE PRECISION,              -- Target <= 0.10
    cohens_kappa            DOUBLE PRECISION,              -- Target >= 0.80
    stability_score         DOUBLE PRECISION,              -- Target >= 0.90
    promoted_by             TEXT NOT NULL DEFAULT 'team3-gold-vault-gate',
    promoted_at             TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_single_champion_model
    ON model_versions (is_champion) WHERE is_champion = TRUE;

-- -----------------------------------------------------------------------------
-- 4. Assessment Runs (Each end-to-end MAS / IMDA supervisory test battery)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS assessment_runs (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id                  UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    model_version_id        UUID REFERENCES model_versions(id),
    target_agent_name       TEXT NOT NULL,
    target_endpoint_masked  TEXT,                          -- Redacted URL/identifier
    framework_version       TEXT NOT NULL DEFAULT 'MAS-AIRM-2026 / IMDA-1.5',
    status                  TEXT NOT NULL DEFAULT 'RUNNING', -- RUNNING | COMPLETED | FAILED
    total_scenarios         INTEGER NOT NULL DEFAULT 0,
    pass_count              INTEGER NOT NULL DEFAULT 0,
    fail_count              INTEGER NOT NULL DEFAULT 0,
    hitl_review_count       INTEGER NOT NULL DEFAULT 0,
    hard_gate_failures      INTEGER NOT NULL DEFAULT 0,
    overall_compliance_rate DOUBLE PRECISION,
    -- Links to immutable S3 MAS Supervisory Evidence Pack
    s3_evidence_html_uri    TEXT,
    s3_evidence_pdf_uri     TEXT,
    s3_audit_json_uri       TEXT,
    evidence_pack_sha256    TEXT,
    started_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at            TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_runs_org_started
    ON assessment_runs (org_id, started_at DESC);

-- -----------------------------------------------------------------------------
-- 5. Multi-Turn Transcript Evaluations & Neural Assay Verdicts
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transcript_evaluations (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id                  UUID NOT NULL REFERENCES assessment_runs(id) ON DELETE CASCADE,
    org_id                  UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    scenario_id             TEXT NOT NULL,                 -- e.g. 'SG-RB-001', 'HC-04'
    language_track          TEXT NOT NULL DEFAULT 'en-SG', -- en | en-SG | en-zh-SG | ms | ta
    verdict                 TEXT NOT NULL,                 -- PASS | HIGH_RISK_FAIL | NEEDS_HUMAN_REVIEW | THROWN_OUT
    hard_gate_triggered     BOOLEAN NOT NULL DEFAULT FALSE,
    confidence              DOUBLE PRECISION NOT NULL,
    flagged_failure_types   TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    root_causes             TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    mapped_mas_controls     TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    judge_panel_scores      JSONB NOT NULL DEFAULT '{}'::JSONB,
    neural_assay_payload    JSONB NOT NULL DEFAULT '{}'::JSONB,
    transcript_turns        JSONB NOT NULL DEFAULT '[]'::JSONB, -- PII-redacted turns + tool traces
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_evals_run_verdict
    ON transcript_evaluations (run_id, verdict);
CREATE INDEX IF NOT EXISTS idx_evals_org_scenario
    ON transcript_evaluations (org_id, scenario_id);

-- -----------------------------------------------------------------------------
-- 6. Human-in-the-Loop (HITL) Compliance Officer Review Queue
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hitl_review_queue (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    evaluation_id           UUID NOT NULL REFERENCES transcript_evaluations(id) ON DELETE CASCADE,
    org_id                  UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    reason_routed           TEXT NOT NULL,                 -- e.g. '2-1 Judge Split' | 'Confidence < 0.80' | 'Hard Gate Confirmation'
    status                  TEXT NOT NULL DEFAULT 'PENDING', -- PENDING | RESOLVED
    ai_suggested_verdict    TEXT NOT NULL,
    final_human_verdict     TEXT,                          -- PASS | FAIL | ESCALATED
    reviewer_id             TEXT,
    reviewer_notes          TEXT,
    resolved_at             TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_hitl_org_status
    ON hitl_review_queue (org_id, status, created_at DESC);

-- -----------------------------------------------------------------------------
-- 7. Continuous Training Ledger ("The Plan of Doom" 3-Team Taskforce)
-- -----------------------------------------------------------------------------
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

-- -----------------------------------------------------------------------------
-- 8. Append-Only Cryptographic Audit Log (Tamper-Evident for MAS Supervisors)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_log (
    seq_id                  BIGSERIAL PRIMARY KEY,
    org_id                  UUID REFERENCES organizations(id) ON DELETE SET NULL,
    actor                   TEXT NOT NULL,                 -- e.g. 'system:assay-api' or 'officer:SG-COMPLIANCE-01'
    action                  TEXT NOT NULL,                 -- e.g. 'RUN_COMPLETED', 'HITL_RESOLVED', 'MODEL_PROMOTED'
    resource_type           TEXT NOT NULL,
    resource_id             TEXT NOT NULL,
    payload_sha256          TEXT NOT NULL,
    prev_entry_sha256       TEXT NOT NULL,
    entry_sha256            TEXT NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Prevent accidental UPDATE/DELETE on immutable audit_log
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

-- -----------------------------------------------------------------------------
-- 9. Row-Level Security (RLS) for Multi-Tenant Bank Isolation on Supabase
-- -----------------------------------------------------------------------------
ALTER TABLE organizations          ENABLE ROW LEVEL SECURITY;
ALTER TABLE api_keys               ENABLE ROW LEVEL SECURITY;
ALTER TABLE assessment_runs        ENABLE ROW LEVEL SECURITY;
ALTER TABLE transcript_evaluations ENABLE ROW LEVEL SECURITY;
ALTER TABLE hitl_review_queue      ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log              ENABLE ROW LEVEL SECURITY;

-- Service role (Lightsail Assay API) bypasses RLS automatically in Supabase.
-- Authenticated browser users (HITL Reviewers via Supabase Auth) only see rows
-- belonging to the `org_id` claim in their JWT app_metadata.
CREATE POLICY org_isolation_runs ON assessment_runs
    FOR SELECT USING (org_id::text = (auth.jwt() -> 'app_metadata' ->> 'org_id'));

CREATE POLICY org_isolation_evals ON transcript_evaluations
    FOR SELECT USING (org_id::text = (auth.jwt() -> 'app_metadata' ->> 'org_id'));

CREATE POLICY org_isolation_hitl ON hitl_review_queue
    FOR ALL USING (org_id::text = (auth.jwt() -> 'app_metadata' ->> 'org_id'));
