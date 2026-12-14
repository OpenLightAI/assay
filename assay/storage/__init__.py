"""Cloud storage & relational audit adapters for OpenLight / Assay.

Supports all three hosting profiles:
  - `minimal`:    Cloudflare R2 + Neon Free Postgres
  - `optimal`:    AWS S3 (ap-southeast-1) + Supabase Pro Postgres
  - `enterprise`: AWS S3 KMS/WORM Object Lock + AWS RDS Multi-AZ
  - Automatic graceful fallback to local disk (`model/checkpoints/`, `outputs/`) for offline dev
"""

from assay.storage.cloud_store import (
    CHAMPION_FILES,
    PostgresAuditStore,
    S3ArtifactStore,
    compute_file_sha256,
    compute_payload_sha256,
    get_storage_health,
)

__all__ = [
    "CHAMPION_FILES",
    "S3ArtifactStore",
    "PostgresAuditStore",
    "compute_file_sha256",
    "compute_payload_sha256",
    "get_storage_health",
]
