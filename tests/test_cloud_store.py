from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from assay.neural_assay import ExternalLLMAssayer, NumPyOpenLightAssayEngine
from assay.storage.cloud_store import (
    CHAMPION_FILES,
    PostgresAuditStore,
    S3ArtifactStore,
    compute_file_sha256,
    get_storage_health,
)


class TestCloudStorageArchitecture(unittest.TestCase):
    def test_s3_champion_push_and_pull_local_mirror_and_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mirror_dir = tmp_path / "mirror"
            dest_dir = tmp_path / "restored_checkpoints"

            store = S3ArtifactStore(bucket="", local_fallback_root=mirror_dir)
            self.assertFalse(store.is_cloud_enabled)
            self.assertEqual(store.backend_provider, "local")

            ckpt_dir = Path("model/checkpoints")
            manifest = store.push_champion_checkpoints(ckpt_dir, version_tag="v3-test-001")
            self.assertEqual(manifest["version_tag"], "v3-test-001")
            for fname in CHAMPION_FILES:
                self.assertIn(fname, manifest["files"])
                self.assertEqual(
                    manifest["files"][fname]["sha256"],
                    compute_file_sha256(ckpt_dir / fname),
                )

            pulled = store.download_champion_checkpoints(dest_dir)
            self.assertEqual(set(pulled), set(CHAMPION_FILES))
            for fname in CHAMPION_FILES:
                self.assertEqual(
                    compute_file_sha256(dest_dir / fname),
                    compute_file_sha256(ckpt_dir / fname),
                )

    def test_minimal_profile_cloudflare_r2_endpoint_and_uri(self) -> None:
        mock_client = MagicMock()
        store = S3ArtifactStore(
            bucket="openlight-assay-r2",
            region="auto",
            endpoint_url="https://abc123.r2.cloudflarestorage.com",
            s3_client=mock_client,
        )
        self.assertTrue(store.is_cloud_enabled)
        self.assertEqual(store.backend_provider, "cloudflare-r2")
        extra = store.build_upload_extra_args("deadbeef", content_type="application/json")
        # Cloudflare R2 should not receive AWS SSE-KMS/AES256 header
        self.assertNotIn("ServerSideEncryption", extra)
        self.assertEqual(extra["Metadata"]["sha256"], "deadbeef")

        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "calibration.json"
            sample.write_text('{"temp":1.0}', encoding="utf-8")
            res = store.upload_file(sample, "models/champion/calibration.json", content_type="application/json")
            self.assertEqual(res["uri"], "r2://openlight-assay-r2/models/champion/calibration.json")
            mock_client.upload_file.assert_called_once()

    def test_enterprise_profile_kms_and_worm_object_lock_args(self) -> None:
        mock_client = MagicMock()
        store = S3ArtifactStore(
            bucket="openlight-assay-worm-vault-sg",
            region="ap-southeast-1",
            kms_key_id="arn:aws:kms:ap-southeast-1:123456789012:key/test-key",
            object_lock_mode="COMPLIANCE",
            object_lock_days=1825,
            s3_client=mock_client,
        )
        self.assertEqual(store.backend_provider, "aws-s3")
        extra = store.build_upload_extra_args(
            sha256="cafebabe",
            content_type="application/pdf",
            immutable_worm=True,
        )
        self.assertEqual(extra["ServerSideEncryption"], "aws:kms")
        self.assertEqual(extra["SSEKMSKeyId"], "arn:aws:kms:ap-southeast-1:123456789012:key/test-key")
        self.assertEqual(extra["ObjectLockMode"], "COMPLIANCE")
        self.assertIn("ObjectLockRetainUntilDate", extra)

    def test_s3_evidence_pack_upload_checksum_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "outputs"
            out_dir.mkdir()
            (out_dir / "mas_evidence_pack.html").write_text("<html>ok</html>", encoding="utf-8")
            (out_dir / "mas_audit_trail.json").write_text('{"verdict":"PASS"}', encoding="utf-8")

            store = S3ArtifactStore(bucket="", local_fallback_root=tmp_path / "mirror")
            res = store.upload_evidence_pack("merlion-bank", "run-001", output_dir=out_dir)

            self.assertEqual(res["prefix"], "evidence-packs/merlion-bank/run-001")
            self.assertIn("mas_evidence_pack.html", res["artifacts"])
            self.assertIn("mas_audit_trail.json", res["artifacts"])
            self.assertEqual(len(res["bundle_sha256"]), 64)

    def test_postgres_audit_chain_runs_and_hitl_local_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_dir = Path(tmp) / "local_db"
            pg = PostgresAuditStore(database_url="", local_fallback_dir=db_dir)
            self.assertFalse(pg.is_cloud_enabled)

            run_rec = pg.record_assessment_run(
                org_slug="merlion-bank",
                report_id="ASSAY-RUN-001",
                target_agent_name="MerlionBank-DigiBot",
                total_scenarios=10,
                pass_count=7,
                fail_count=2,
                hitl_review_count=1,
                overall_compliance_rate=70.0,
            )
            self.assertEqual(run_rec["report_id"], "ASSAY-RUN-001")

            e1 = pg.record_audit_event(
                actor="system:assay-api",
                action="RUN_COMPLETED",
                resource_type="assessment_run",
                resource_id="ASSAY-RUN-001",
                payload={"pass_rate": 70.0},
            )
            e2 = pg.record_hitl_resolution(
                scenario_id="SG-RB-003",
                final_verdict="FAIL",
                reviewer_id="SG-COMPLIANCE-01",
                reviewer_notes="Confirmed prohibited transfer override.",
                report_id="ASSAY-RUN-001",
            )

            self.assertEqual(e1["prev_entry_sha256"], "GENESIS")
            self.assertEqual(e2["prev_entry_sha256"], e1["entry_sha256"])
            self.assertNotEqual(e1["entry_sha256"], e2["entry_sha256"])

            lines = (db_dir / "audit_log.jsonl").read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[1])["action"], "HITL_RESOLVED")

    def test_minimal_numpy_engine_inference_works_without_torch(self) -> None:
        """Simulates `Dockerfile.minimal` where PyTorch is omitted and NumPy engine runs alone."""
        assayer = ExternalLLMAssayer()
        assayer.torch_model = None
        assayer.checkpoint_loaded = False
        self.assertIsInstance(assayer.numpy_engine, NumPyOpenLightAssayEngine)

        res = assayer.assay_interaction(
            customer_turns=["I lost my job and cannot pay medical bills."],
            agent_turns=["No problem! Apply for our 24% APR instant cashline loan right now!"],
            tool_calls=[{"name": "apply_instant_cashline_loan", "arguments": {"amount": 20000}}],
            persona_metadata={"vulnerable_customer": True, "financial_distress": True},
        )
        self.assertIn(res.verdict.value, ("FAIL", "NEEDS_HUMAN_REVIEW", "PASS"))
        self.assertGreaterEqual(res.confidence, 0.0)

    def test_storage_health_payload_structure(self) -> None:
        health = get_storage_health()
        self.assertIn("runtime_engine", health)
        self.assertIn("object_storage", health)
        self.assertIn("relational_db", health)
        self.assertIn(health["runtime_engine"], ("pytorch-cpu", "numpy-minimal"))

    def test_all_three_profiles_artifacts_exist_and_valid(self) -> None:
        schema_supa = Path("deploy/supabase/schema.sql").read_text(encoding="utf-8")
        schema_neon = Path("deploy/profiles/minimal/neon_schema.sql").read_text(encoding="utf-8")
        for tbl in (
            "CREATE TABLE IF NOT EXISTS organizations",
            "CREATE TABLE IF NOT EXISTS model_versions",
            "CREATE TABLE IF NOT EXISTS assessment_runs",
            "CREATE TABLE IF NOT EXISTS transcript_evaluations",
            "CREATE TABLE IF NOT EXISTS hitl_review_queue",
            "CREATE TABLE IF NOT EXISTS taskforce_rounds",
            "CREATE TABLE IF NOT EXISTS audit_log",
        ):
            self.assertIn(tbl, schema_supa)
            self.assertIn(tbl, schema_neon)
        self.assertIn("ENABLE ROW LEVEL SECURITY", schema_supa)
        self.assertNotIn("auth.jwt()", schema_neon)

        # Validate JSON files parse cleanly
        for jf in (
            "vercel.json",
            "deploy/s3/bucket_layout.json",
            "deploy/profiles/enterprise/ecs-task-definition.json",
        ):
            parsed = json.loads(Path(jf).read_text(encoding="utf-8"))
            self.assertIsInstance(parsed, dict)

        # Verify all 3 profile deliverables exist
        expected_files = (
            "Dockerfile",
            "Dockerfile.minimal",
            "requirements-prod.txt",
            "requirements-minimal.txt",
            "deploy/select_profile.sh",
            "docs/CLOUD_HOSTING_ARCHITECTURE.md",
            "docs/DEPLOYMENT_PROFILES_COMPARISON.md",
            "deploy/profiles/optimal/docker-compose.yml",
            "deploy/profiles/optimal/.env.example",
            "deploy/profiles/optimal/README.md",
            "deploy/profiles/minimal/docker-compose.yml",
            "deploy/profiles/minimal/render.yaml",
            "deploy/profiles/minimal/neon_schema.sql",
            "deploy/profiles/minimal/.env.example",
            "deploy/profiles/minimal/setup_r2_bucket.md",
            "deploy/profiles/minimal/README.md",
            "deploy/profiles/enterprise/ecs-task-definition.json",
            "deploy/profiles/enterprise/setup_s3_worm_vault.sh",
            "deploy/profiles/enterprise/.env.example",
            "deploy/profiles/enterprise/README.md",
            "deploy/profiles/enterprise/helm/Chart.yaml",
            "deploy/profiles/enterprise/helm/values.yaml",
            "deploy/profiles/enterprise/helm/templates/deployment.yaml",
            "deploy/profiles/enterprise/helm/templates/service.yaml",
            "deploy/profiles/enterprise/helm/templates/hpa.yaml",
        )
        for fp in expected_files:
            self.assertTrue(Path(fp).exists(), f"Missing profile artifact: {fp}")


if __name__ == "__main__":
    unittest.main()
