#!/usr/bin/env bash
set -euo pipefail

# Sync latest promoted OpenLightAssayNet checkpoints from S3 if configured
if [[ -n "${S3_BUCKET:-}" && "${S3_SYNC_ON_BOOT:-1}" == "1" ]]; then
  echo "[assay-entrypoint] Syncing champion model checkpoints from s3://${S3_BUCKET}/models/champion/..."
  python -c "from assay.storage.cloud_store import S3ArtifactStore; store = S3ArtifactStore(); store.download_champion_checkpoints('/app/model/checkpoints')" || \
    echo "[assay-entrypoint] WARNING: S3 checkpoint sync skipped/failed; falling back to bundled local checkpoints."
fi

MODE="${1:-api}"
shift || true

case "$MODE" in
  api)
    exec python -m assay.server \
      --host "${ASSAY_HOST:-0.0.0.0}" \
      --port "${PORT:-${ASSAY_PORT:-8080}}" \
      --output-dir "${ASSAY_OUTPUT_DIR:-/app/outputs}" \
      --no-boot-demo \
      "$@"
    ;;
  taskforce)
    exec python /app/run_taskforce.py \
      --daemon \
      --provider "${TASKFORCE_PROVIDER:-auto}" \
      --interval-seconds "${TASKFORCE_INTERVAL_SECONDS:-3600}" \
      --rounds "${TASKFORCE_ROUNDS_PER_WAKE:-1}" \
      --scenarios-per-round "${TASKFORCE_SCENARIOS_PER_ROUND:-32}" \
      "$@"
    ;;
  *)
    exec "$MODE" "$@"
    ;;
esac
