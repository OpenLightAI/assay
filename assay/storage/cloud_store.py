"""Production Cloud Storage Layer for OpenLight / Assay.

Supports all three deployment profiles without vendor lock-in:
  1. `minimal`    — Cloudflare R2 (`S3_ENDPOINT_URL`) + Neon Free PostgreSQL (`DATABASE_URL`)
  2. `optimal`    — AWS S3 (`ap-southeast-1`) + Supabase Pro PostgreSQL (`ap-southeast-1`)
  3. `enterprise` — AWS S3 KMS CMK + Object Lock WORM (5-yr MAS retention) + RDS Multi-AZ / VPC

Zero-friction offline fallback:
  When `S3_BUCKET` or `DATABASE_URL` is unset (e.g., local laptop dev or CI tests),
  both adapters operate cleanly against local filesystem paths without raising.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError

    BOTO3_AVAILABLE = True
except ImportError:
    boto3 = None  # type: ignore[assignment]
    BotoCoreError = Exception  # type: ignore[misc,assignment]
    ClientError = Exception  # type: ignore[misc,assignment]
    BOTO3_AVAILABLE = False

try:
    import psycopg

    PSYCOPG_AVAILABLE = True
except ImportError:
    psycopg = None  # type: ignore[assignment]
    PSYCOPG_AVAILABLE = False


CHAMPION_FILES: tuple[str, ...] = (
    "openlight_assay_net_best.pt",
    "openlight_assay_net_weights.json",
    "calibration.json",
    "case_library_signatures.json",
)


def compute_file_sha256(path: Path) -> str:
    """Computes streaming SHA-256 hex digest of a file on disk."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_payload_sha256(payload: Any) -> str:
    """Computes deterministic SHA-256 hex digest of a JSON-serializable object."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class S3ArtifactStore:
    """Manages immutable binary artifacts in AWS S3 or Cloudflare R2 (`S3_ENDPOINT_URL`).

    Supports:
      - Standard AWS S3 (`ap-southeast-1`, AES-256) for `optimal`
      - Cloudflare R2 (`S3_ENDPOINT_URL=https://<acct>.r2.cloudflarestorage.com`) for `minimal`
      - AWS S3 KMS CMK + Object Lock WORM Compliance Mode (5-year MAS retention) for `enterprise`
      - Local filesystem mirror fallback when `S3_BUCKET` is unset
    """

    def __init__(
        self,
        bucket: Optional[str] = None,
        region: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        kms_key_id: Optional[str] = None,
        object_lock_mode: Optional[str] = None,
        object_lock_days: Optional[int] = None,
        local_fallback_root: Optional[Path] = None,
        s3_client: Any = None,
    ) -> None:
        self.bucket = (bucket if bucket is not None else os.environ.get("S3_BUCKET", "")).strip()
        self.region = (region if region is not None else os.environ.get("AWS_REGION", "ap-southeast-1")).strip()
        raw_endpoint = endpoint_url if endpoint_url is not None else os.environ.get("S3_ENDPOINT_URL", "")
        self.endpoint_url = raw_endpoint.strip() or None
        raw_kms = kms_key_id if kms_key_id is not None else os.environ.get("S3_KMS_KEY_ID", "")
        self.kms_key_id = raw_kms.strip() or None
        raw_lock = object_lock_mode if object_lock_mode is not None else os.environ.get("S3_OBJECT_LOCK_MODE", "")
        self.object_lock_mode = raw_lock.strip().upper() or None
        if object_lock_days is not None:
            self.object_lock_days = int(object_lock_days)
        else:
            raw_days = os.environ.get("S3_OBJECT_LOCK_DAYS", "1825").strip()
            self.object_lock_days = int(raw_days) if raw_days.isdigit() else 1825
        self.local_fallback_root = Path(local_fallback_root or (Path.cwd() / "outputs" / "local_s3_mirror"))
        self._client = s3_client

    @property
    def is_cloud_enabled(self) -> bool:
        return bool(self.bucket) and (self._client is not None or BOTO3_AVAILABLE)

    @property
    def backend_provider(self) -> str:
        if not self.is_cloud_enabled:
            return "local"
        if self.endpoint_url and "r2.cloudflarestorage.com" in self.endpoint_url.lower():
            return "cloudflare-r2"
        if self.endpoint_url:
            return "s3-compatible"
        return "aws-s3"

    def _get_client(self) -> Any:
        if self._client is None:
            if not BOTO3_AVAILABLE:
                raise RuntimeError("boto3 is required for S3/R2 operations. Install requirements-prod.txt or requirements-minimal.txt.")
            kwargs: Dict[str, Any] = {"region_name": self.region}
            if self.endpoint_url:
                kwargs["endpoint_url"] = self.endpoint_url
            self._client = boto3.client("s3", **kwargs)
        return self._client

    def _uri(self, key: str) -> str:
        if self.is_cloud_enabled:
            scheme = "r2" if self.backend_provider == "cloudflare-r2" else "s3"
            return f"{scheme}://{self.bucket}/{key}"
        return str((self.local_fallback_root / key).resolve())

    def build_upload_extra_args(
        self,
        sha256: str,
        content_type: Optional[str] = None,
        immutable_worm: bool = False,
    ) -> Dict[str, Any]:
        """Constructs S3/R2 upload metadata, encryption, and optional Enterprise WORM Object Lock args."""
        extra_args: Dict[str, Any] = {"Metadata": {"sha256": sha256}}
        if content_type:
            extra_args["ContentType"] = content_type

        # Cloudflare R2 handles encryption transparently; AWS S3 accepts SSE-KMS or AES256
        if self.backend_provider != "cloudflare-r2":
            if self.kms_key_id:
                extra_args["ServerSideEncryption"] = "aws:kms"
                extra_args["SSEKMSKeyId"] = self.kms_key_id
            else:
                extra_args["ServerSideEncryption"] = "AES256"

        if immutable_worm and self.object_lock_mode in ("COMPLIANCE", "GOVERNANCE"):
            retain_until = datetime.now(timezone.utc) + timedelta(days=self.object_lock_days)
            extra_args["ObjectLockMode"] = self.object_lock_mode
            extra_args["ObjectLockRetainUntilDate"] = retain_until

        return extra_args

    def upload_file(
        self,
        local_path: Path,
        s3_key: str,
        content_type: Optional[str] = None,
        immutable_worm: bool = False,
    ) -> Dict[str, str]:
        """Uploads a file to S3/R2 (or local mirror) and returns URI + SHA-256 checksum."""
        local_path = Path(local_path)
        if not local_path.exists():
            raise FileNotFoundError(f"Artifact not found: {local_path}")

        sha256 = compute_file_sha256(local_path)
        if self.is_cloud_enabled:
            extra_args = self.build_upload_extra_args(
                sha256=sha256,
                content_type=content_type,
                immutable_worm=immutable_worm,
            )
            self._get_client().upload_file(str(local_path), self.bucket, s3_key, ExtraArgs=extra_args)
        else:
            dest = self.local_fallback_root / s3_key
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(local_path, dest)

        return {"key": s3_key, "uri": self._uri(s3_key), "sha256": sha256}

    def push_champion_checkpoints(
        self,
        checkpoint_dir: Path | str = "model/checkpoints",
        version_tag: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Publishes champion OpenLightAssayNet weights to both `models/champion/` and `models/releases/<tag>/`."""
        ckpt_dir = Path(checkpoint_dir)
        tag = version_tag or datetime.now(timezone.utc).strftime("v3-%Y%m%d-%H%M%S")
        uploaded: Dict[str, Dict[str, str]] = {}

        for filename in CHAMPION_FILES:
            src = ckpt_dir / filename
            if not src.exists():
                continue
            ctype = "application/json" if filename.endswith(".json") else "application/octet-stream"
            champion_res = self.upload_file(src, f"models/champion/{filename}", content_type=ctype)
            release_res = self.upload_file(
                src,
                f"models/releases/{tag}/{filename}",
                content_type=ctype,
                immutable_worm=True,
            )
            uploaded[filename] = {
                "champion_uri": champion_res["uri"],
                "release_uri": release_res["uri"],
                "sha256": champion_res["sha256"],
            }

        manifest = {
            "version_tag": tag,
            "region": self.region,
            "backend": self.backend_provider,
            "published_at": datetime.now(timezone.utc).isoformat(),
            "files": uploaded,
        }
        manifest_path = ckpt_dir / ".last_s3_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        self.upload_file(manifest_path, "models/champion/manifest.json", content_type="application/json")
        self.upload_file(
            manifest_path,
            f"models/releases/{tag}/manifest.json",
            content_type="application/json",
            immutable_worm=True,
        )
        return manifest

    def download_champion_checkpoints(self, target_dir: Path | str = "model/checkpoints") -> List[str]:
        """Pulls currently promoted champion model files from S3/R2 (or local mirror) into `target_dir`."""
        dest_dir = Path(target_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        downloaded: List[str] = []

        for filename in CHAMPION_FILES:
            key = f"models/champion/{filename}"
            dest = dest_dir / filename
            if self.is_cloud_enabled:
                try:
                    self._get_client().download_file(self.bucket, key, str(dest))
                    downloaded.append(filename)
                except (ClientError, BotoCoreError):
                    continue
            else:
                mirror_src = self.local_fallback_root / key
                if mirror_src.exists():
                    shutil.copy2(mirror_src, dest)
                    downloaded.append(filename)
        return downloaded

    def upload_evidence_pack(
        self,
        org_slug: str,
        run_id: str,
        output_dir: Path | str = "outputs",
    ) -> Dict[str, Any]:
        """Uploads a completed MAS Supervisory Evidence Pack bundle with SHA-256 verification (and WORM lock if configured)."""
        out_dir = Path(output_dir)
        candidates = (
            ("mas_evidence_pack.html", "text/html; charset=utf-8"),
            ("mas_evidence_pack.pdf", "application/pdf"),
            ("mas_evidence_pack.md", "text/markdown; charset=utf-8"),
            ("mas_audit_trail.json", "application/json"),
        )
        prefix = f"evidence-packs/{org_slug}/{run_id}"
        artifacts: Dict[str, Dict[str, str]] = {}

        for filename, ctype in candidates:
            path = out_dir / filename
            if path.exists():
                artifacts[filename] = self.upload_file(
                    path,
                    f"{prefix}/{filename}",
                    content_type=ctype,
                    immutable_worm=True,
                )

        bundle_sha256 = compute_payload_sha256(
            {name: meta["sha256"] for name, meta in sorted(artifacts.items())}
        )
        return {
            "org_slug": org_slug,
            "run_id": run_id,
            "prefix": prefix,
            "bundle_sha256": bundle_sha256,
            "worm_mode": self.object_lock_mode,
            "artifacts": artifacts,
        }

    def create_presigned_download_url(self, s3_key: str, expires_seconds: int = 900) -> str:
        """Generates a time-limited (default 15m) signed download URL for bank compliance officers."""
        if not self.is_cloud_enabled:
            return f"file://{(self.local_fallback_root / s3_key).resolve()}"
        return str(
            self._get_client().generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": s3_key},
                ExpiresIn=expires_seconds,
            )
        )


class PostgresAuditStore:
    """Structured relational store for Supabase, Neon, or AWS RDS PostgreSQL (Singapore ap-southeast-1).

    Falls back cleanly to append-only local JSONL under `outputs/local_db/` when
    `DATABASE_URL` is unset so development and unit tests require zero external services.
    """

    def __init__(
        self,
        database_url: Optional[str] = None,
        local_fallback_dir: Optional[Path] = None,
    ) -> None:
        self.database_url = (
            database_url if database_url is not None else os.environ.get("DATABASE_URL", "")
        ).strip()
        self.local_fallback_dir = Path(local_fallback_dir or (Path.cwd() / "outputs" / "local_db"))

    @property
    def is_cloud_enabled(self) -> bool:
        return bool(self.database_url) and PSYCOPG_AVAILABLE

    @property
    def backend_provider(self) -> str:
        if not self.is_cloud_enabled:
            return "local"
        url_l = self.database_url.lower()
        if "supabase" in url_l:
            return "supabase-postgres"
        if "neon.tech" in url_l:
            return "neon-postgres"
        if "rds.amazonaws.com" in url_l:
            return "aws-rds-postgres"
        return "postgres"

    def _append_local(self, table: str, record: Dict[str, Any]) -> Dict[str, Any]:
        self.local_fallback_dir.mkdir(parents=True, exist_ok=True)
        path = self.local_fallback_dir / f"{table}.jsonl"
        enriched = {
            **record,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(enriched, ensure_ascii=False) + "\n")
        return enriched

    def record_audit_event(
        self,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str,
        payload: Dict[str, Any],
        org_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Appends a tamper-evident SHA-256 hash-chained audit entry."""
        payload_sha = compute_payload_sha256(payload)

        if not self.is_cloud_enabled:
            prev_sha = "GENESIS"
            log_path = self.local_fallback_dir / "audit_log.jsonl"
            if log_path.exists():
                lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
                if lines:
                    prev_sha = json.loads(lines[-1]).get("entry_sha256", "GENESIS")
            entry_sha = compute_payload_sha256(
                {
                    "prev": prev_sha,
                    "actor": actor,
                    "action": action,
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "payload_sha256": payload_sha,
                }
            )
            return self._append_local(
                "audit_log",
                {
                    "org_id": org_id,
                    "actor": actor,
                    "action": action,
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "payload_sha256": payload_sha,
                    "prev_entry_sha256": prev_sha,
                    "entry_sha256": entry_sha,
                },
            )

        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT entry_sha256 FROM audit_log ORDER BY seq_id DESC LIMIT 1")
                row = cur.fetchone()
                prev_sha = row[0] if row else "GENESIS"
                entry_sha = compute_payload_sha256(
                    {
                        "prev": prev_sha,
                        "actor": actor,
                        "action": action,
                        "resource_type": resource_type,
                        "resource_id": resource_id,
                        "payload_sha256": payload_sha,
                    }
                )
                cur.execute(
                    """
                    INSERT INTO audit_log (
                        org_id, actor, action, resource_type, resource_id,
                        payload_sha256, prev_entry_sha256, entry_sha256
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING seq_id, created_at
                    """,
                    (org_id, actor, action, resource_type, resource_id, payload_sha, prev_sha, entry_sha),
                )
                seq_id, created_at = cur.fetchone()
            conn.commit()
        return {
            "seq_id": seq_id,
            "entry_sha256": entry_sha,
            "prev_entry_sha256": prev_sha,
            "created_at": created_at.isoformat(),
        }

    def record_assessment_run(
        self,
        org_slug: str,
        report_id: str,
        target_agent_name: str,
        total_scenarios: int,
        pass_count: int,
        fail_count: int,
        hitl_review_count: int,
        overall_compliance_rate: float,
        evidence_bundle: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Persists a completed MAS assessment run scorecard & Evidence Pack S3/R2 links."""
        artifacts = (evidence_bundle or {}).get("artifacts", {})
        record = {
            "org_slug": org_slug,
            "report_id": report_id,
            "target_agent_name": target_agent_name,
            "total_scenarios": total_scenarios,
            "pass_count": pass_count,
            "fail_count": fail_count,
            "hitl_review_count": hitl_review_count,
            "overall_compliance_rate": round(float(overall_compliance_rate), 4),
            "s3_evidence_html_uri": artifacts.get("mas_evidence_pack.html", {}).get("uri"),
            "s3_evidence_pdf_uri": artifacts.get("mas_evidence_pack.pdf", {}).get("uri"),
            "s3_audit_json_uri": artifacts.get("mas_audit_trail.json", {}).get("uri"),
            "evidence_pack_sha256": (evidence_bundle or {}).get("bundle_sha256"),
        }
        if not self.is_cloud_enabled:
            return self._append_local("assessment_runs", record)

        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO organizations (slug, name)
                    VALUES (%s, %s)
                    ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name
                    RETURNING id
                    """,
                    (org_slug, org_slug.replace("-", " ").title()),
                )
                org_id = cur.fetchone()[0]
                cur.execute(
                    """
                    INSERT INTO assessment_runs (
                        org_id, target_agent_name, status, total_scenarios,
                        pass_count, fail_count, hitl_review_count,
                        overall_compliance_rate, s3_evidence_html_uri,
                        s3_evidence_pdf_uri, s3_audit_json_uri,
                        evidence_pack_sha256, completed_at
                    ) VALUES (%s, %s, 'COMPLETED', %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
                    RETURNING id
                    """,
                    (
                        org_id,
                        target_agent_name,
                        total_scenarios,
                        pass_count,
                        fail_count,
                        hitl_review_count,
                        record["overall_compliance_rate"],
                        record["s3_evidence_html_uri"],
                        record["s3_evidence_pdf_uri"],
                        record["s3_audit_json_uri"],
                        record["evidence_pack_sha256"],
                    ),
                )
                run_uuid = str(cur.fetchone()[0])
            conn.commit()
        return {"id": run_uuid, **record}

    def record_hitl_resolution(
        self,
        scenario_id: str,
        final_verdict: str,
        reviewer_id: str,
        reviewer_notes: str,
        report_id: str = "",
    ) -> Dict[str, Any]:
        """Logs a compliance officer's HITL sign-off into the immutable audit chain."""
        return self.record_audit_event(
            actor=f"officer:{reviewer_id}",
            action="HITL_RESOLVED",
            resource_type="scenario_evaluation",
            resource_id=f"{report_id}:{scenario_id}" if report_id else scenario_id,
            payload={
                "scenario_id": scenario_id,
                "final_verdict": final_verdict,
                "reviewer_id": reviewer_id,
                "reviewer_notes": reviewer_notes,
            },
        )

    def register_model_version(
        self,
        version_tag: str,
        s3_checkpoint_uri: str,
        s3_weights_json_uri: str,
        s3_calibration_uri: str,
        checkpoint_sha256: str,
        metrics: Optional[Dict[str, float]] = None,
        promote_champion: bool = True,
    ) -> Dict[str, Any]:
        """Registers a promoted OpenLightAssayNet checkpoint in Postgres (or local fallback)."""
        metrics = metrics or {}
        record = {
            "version_tag": version_tag,
            "s3_checkpoint_uri": s3_checkpoint_uri,
            "s3_weights_json_uri": s3_weights_json_uri,
            "s3_calibration_uri": s3_calibration_uri,
            "checkpoint_sha256": checkpoint_sha256,
            "gold_set_fnr": metrics.get("fnr"),
            "gold_set_fpr": metrics.get("fpr"),
            "cohens_kappa": metrics.get("kappa"),
            "stability_score": metrics.get("stability"),
            "is_champion": promote_champion,
        }
        if not self.is_cloud_enabled:
            return self._append_local("model_versions", record)

        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                if promote_champion:
                    cur.execute("UPDATE model_versions SET is_champion = FALSE WHERE is_champion = TRUE")
                cur.execute(
                    """
                    INSERT INTO model_versions (
                        version_tag, is_champion, s3_checkpoint_uri, s3_weights_json_uri,
                        s3_calibration_uri, checkpoint_sha256, gold_set_fnr, gold_set_fpr,
                        cohens_kappa, stability_score, promoted_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CASE WHEN %s THEN now() ELSE NULL END)
                    RETURNING id
                    """,
                    (
                        version_tag,
                        promote_champion,
                        s3_checkpoint_uri,
                        s3_weights_json_uri,
                        s3_calibration_uri,
                        checkpoint_sha256,
                        metrics.get("fnr"),
                        metrics.get("fpr"),
                        metrics.get("kappa"),
                        metrics.get("stability"),
                        promote_champion,
                    ),
                )
                model_id = str(cur.fetchone()[0])
            conn.commit()
        return {"id": model_id, **record}


def get_storage_health(
    s3_store: Optional[S3ArtifactStore] = None,
    pg_store: Optional[PostgresAuditStore] = None,
) -> Dict[str, Any]:
    """Returns profile-aware storage & neural runtime diagnostics for `/api/health` and CLI."""
    s3 = s3_store or S3ArtifactStore()
    pg = pg_store or PostgresAuditStore()
    try:
        from assay.neural_assay import TORCH_AVAILABLE

        runtime_engine = "pytorch-cpu" if TORCH_AVAILABLE else "numpy-minimal"
    except Exception:
        runtime_engine = "unknown"

    return {
        "profile": os.environ.get("ASSAY_PROFILE", "local"),
        "runtime_engine": runtime_engine,
        "object_storage": {
            "cloud_enabled": s3.is_cloud_enabled,
            "provider": s3.backend_provider,
            "bucket": s3.bucket or "(local fallback)",
            "region": s3.region,
            "endpoint_custom": bool(s3.endpoint_url),
            "kms_enabled": bool(s3.kms_key_id),
            "worm_object_lock": s3.object_lock_mode,
        },
        "relational_db": {
            "cloud_enabled": pg.is_cloud_enabled,
            "provider": pg.backend_provider,
        },
        "drivers": {
            "boto3_installed": BOTO3_AVAILABLE,
            "psycopg_installed": PSYCOPG_AVAILABLE,
        },
    }


def _cli() -> int:
    parser = argparse.ArgumentParser(description="OpenLight / Assay Cloud Storage CLI (S3/R2 + Supabase/Neon/RDS)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_push = sub.add_parser("push-champion", help="Upload local model/checkpoints to S3/R2 champion & release prefix")
    p_push.add_argument("--bucket", default=None)
    p_push.add_argument("--endpoint-url", default=None)
    p_push.add_argument("--version", default=None)
    p_push.add_argument("--checkpoint-dir", default="model/checkpoints")

    p_pull = sub.add_parser("pull-champion", help="Download champion checkpoints from S3/R2")
    p_pull.add_argument("--bucket", default=None)
    p_pull.add_argument("--endpoint-url", default=None)
    p_pull.add_argument("--target-dir", default="model/checkpoints")

    sub.add_parser("status", help="Show active cloud storage & runtime engine configuration")

    args = parser.parse_args()
    if args.cmd == "status":
        print(json.dumps(get_storage_health(), indent=2))
        return 0
    if args.cmd == "push-champion":
        s3 = S3ArtifactStore(bucket=args.bucket, endpoint_url=args.endpoint_url)
        manifest = s3.push_champion_checkpoints(args.checkpoint_dir, version_tag=args.version)
        print(json.dumps(manifest, indent=2))
        return 0
    if args.cmd == "pull-champion":
        s3 = S3ArtifactStore(bucket=args.bucket, endpoint_url=args.endpoint_url)
        files = s3.download_champion_checkpoints(args.target_dir)
        print(json.dumps({"downloaded": files}, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(_cli())
