# Profile 1 — Optimal Edition (~\$61–\$82 / mo)

> **Best for:** Active Design Partner Pilots (2–5 Singapore banks, insurers, or AI vendors), live HITL compliance sign-offs, and continuous background Plan-of-Doom model training.

## Architecture
- **Frontend:** Vercel (`vercel.json` at repo root) — global CDN + HTTPS + `/api/*` rewrite.
- **Model & API Host:** AWS Lightsail Singapore (`ap-southeast-1`, **4 GB RAM / 2 vCPU / 80 GB SSD / 4 TB egress**, \$24/mo) running `Dockerfile` (CPU-only PyTorch) + Caddy auto-HTTPS + optional `taskforce-worker`.
- **Relational DB + Auth + Realtime:** Supabase Pro Singapore (`ap-southeast-1`, \$25/mo) with `deploy/supabase/schema.sql` (RLS enabled, daily backups, no auto-pause, SOC 2 Type II).
- **Immutable Object Vault:** AWS S3 Singapore (`ap-southeast-1`, ~\$1–\$2/mo) with Versioning, AES-256 encryption, and 5-year Glacier IR lifecycle (`deploy/s3/setup_s3_bucket.sh`).

## Monthly Cost Breakdown
| Service | Tier | Cost / mo |
| :--- | :--- | ---: |
| Frontend | Vercel Pro (or Cloudflare Pages \$0) | \$20.00 *(or \$0)* |
| Model API + Taskforce | AWS Lightsail 4 GB SG + Static IP + Caddy TLS | \$24.00 |
| Postgres + Auth + RLS | Supabase Pro SG (8 GB, backups) | \$25.00 |
| Object Vault | AWS S3 SG (10–25 GB + Glacier IR) | \$1.00 – \$2.50 |
| Domain + Gemini Flash | Registrar + light live simulation runs | \$11.00 – \$26.00 |
| **Total** | | **~\$81 – \$98 / mo** *(or \$61–\$78 on CF Pages)* |

## Quick Launch
```bash
# 1. Provision S3 Vault & push champion weights
bash deploy/s3/setup_s3_bucket.sh openlight-assay-vault-sg
python3 -m assay.storage push-champion --bucket openlight-assay-vault-sg --version v3.0.0

# 2. Apply SQL schema in Supabase (Singapore ap-southeast-1)
#    Paste deploy/supabase/schema.sql into Supabase SQL Editor

# 3. On Lightsail Singapore host:
sudo bash deploy/lightsail/bootstrap.sh
cp deploy/profiles/optimal/.env.example deploy/profiles/optimal/.env
# Fill secrets in deploy/profiles/optimal/.env
docker compose -f deploy/profiles/optimal/docker-compose.yml up -d --build

# 4. (Optional) Start continuous Taskforce training daemon:
docker compose -f deploy/profiles/optimal/docker-compose.yml --profile taskforce up -d
```
