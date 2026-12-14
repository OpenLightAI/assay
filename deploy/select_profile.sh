#!/usr/bin/env bash
# ==============================================================================
# OpenLight / Assay — Unified Deployment Profile Selector
# Usage: bash deploy/select_profile.sh [minimal|optimal|enterprise]
# ==============================================================================
set -euo pipefail

PROFILE="${1:-}"
if [[ -z "${PROFILE}" ]]; then
  echo "Select an OpenLight / Assay deployment profile:"
  echo "  1) minimal     (\$0-\$7/mo)    — Cloudflare Pages + Lightsail 512MB/1GB (NumPy-only) + Neon Free + R2"
  echo "  2) optimal     (\$61-\$82/mo)  — Vercel + Lightsail 4GB SG (PyTorch CPU + Taskforce) + Supabase Pro + S3"
  echo "  3) enterprise  (\$300+/mo|VPC)— ECS Fargate / Helm Chart + RDS Multi-AZ + S3 KMS WORM (5-Yr MAS)"
  echo ""
  echo "Usage: bash deploy/select_profile.sh <minimal|optimal|enterprise>"
  exit 0
fi

case "${PROFILE}" in
  minimal)
    echo "=============================================================================="
    echo " PROFILE: PRICE-MINIMAL EDITION (\$0-\$7/mo)"
    echo " Runtime: NumPyOpenLightAssayEngine (ZERO PyTorch · ~65MB RAM · ~120MB image)"
    echo " Stack:   Cloudflare Pages (\$0) + Lightsail 512MB/1GB (\$5-\$7) + Neon (\$0) + R2 (\$0)"
    echo "=============================================================================="
    echo "Next steps:"
    echo "  1. cp deploy/profiles/minimal/.env.example deploy/profiles/minimal/.env"
    echo "  2. Run deploy/profiles/minimal/neon_schema.sql in Neon Singapore (ap-southeast-1)"
    echo "  3. Build & start: docker compose -f deploy/profiles/minimal/docker-compose.yml up -d --build"
    echo "  4. Pure \$0 demo alternative: deploy deploy/profiles/minimal/render.yaml on Render Free"
    ;;
  optimal)
    echo "=============================================================================="
    echo " PROFILE: OPTIMAL EDITION (~\$61-\$82/mo Pilot)"
    echo " Runtime: OpenLightAssayNet v3 PyTorch CPU + Background Taskforce Daemon"
    echo " Stack:   Vercel + Lightsail 4GB SG (\$24) + Supabase Pro SG (\$25) + AWS S3 SG (~\$1)"
    echo "=============================================================================="
    echo "Next steps:"
    echo "  1. bash deploy/s3/setup_s3_bucket.sh <your-bucket-name>"
    echo "  2. Run deploy/supabase/schema.sql in Supabase Singapore (ap-southeast-1)"
    echo "  3. cp deploy/profiles/optimal/.env.example deploy/profiles/optimal/.env"
    echo "  4. Build & start: docker compose -f deploy/profiles/optimal/docker-compose.yml up -d --build"
    echo "  5. Enable Taskforce: docker compose -f deploy/profiles/optimal/docker-compose.yml --profile taskforce up -d"
    ;;
  enterprise)
    echo "=============================================================================="
    echo " PROFILE: ENTERPRISE / SOVEREIGN BANK VPC EDITION (~\$300-\$415/mo or \$0 Bank VPC)"
    echo " Runtime: Hardened Non-Root Read-Only Fargate / Kubernetes Pods (Multi-AZ SG)"
    echo " Stack:   ECS Fargate or Helm Chart + RDS Multi-AZ + AWS S3 KMS WORM (5-Yr Lock)"
    echo "=============================================================================="
    echo "Next steps:"
    echo "  1. bash deploy/profiles/enterprise/setup_s3_worm_vault.sh <bucket> <kms-key-arn>"
    echo "  2. Build & push image: docker build -t <registry>/openlight-assay:v3.0.0 ."
    echo "  3. ECS Fargate: register deploy/profiles/enterprise/ecs-task-definition.json"
    echo "  4. Bank VPC K8s: helm upgrade --install openlight-assay deploy/profiles/enterprise/helm"
    ;;
  *)
    echo "Unknown profile '${PROFILE}'. Choose one of: minimal | optimal | enterprise" >&2
    exit 1
    ;;
esac
