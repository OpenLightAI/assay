# Profile 2 — Price-Minimal Edition (\$0–\$7 / mo)

> **Best for:** Bootstrapped MVP, investor & early prospect demos, and zero-burn validation before signing your first paid pilot.

## Why It Costs Almost Nothing
`OpenLightAssayNet v3` includes a pure-NumPy inference engine (`NumPyOpenLightAssayEngine` in `assay/neural_assay.py`) that loads `openlight_assay_net_weights.json` (**11 KB**) + `calibration.json` (**685 B**) + `case_library_signatures.json` (**32 KB**) with **zero PyTorch dependency**.
- **Container Image:** ~120–160 MB (vs. ~700 MB PyTorch)
- **Runtime RAM:** ~65–95 MB (fits effortlessly on a **\$5/mo 512 MB** or **\$7/mo 1 GB** Lightsail instance — or even **Render Free 512 MB** for \$0/mo!)

## Monthly Cost Breakdown
| Component | Option A: Always-On Singapore (Recommended) | Option B: Pure \$0 Demo |
| :--- | ---: | ---: |
| **Frontend (`openlight/`)** | Cloudflare Pages (unlimited bandwidth): **\$0.00** | Cloudflare Pages: **\$0.00** |
| **Model & Assay API (NumPy)** | AWS Lightsail Singapore 512 MB (**\$5**) or 1 GB (**\$7**) | Render Free Singapore (`render.yaml`, sleeps on idle): **\$0.00** |
| **PostgreSQL Database** | Neon Free Singapore (0.5 GB, auto-wakes): **\$0.00** | Neon Free Singapore: **\$0.00** |
| **Object Vault (Weights + PDFs)** | Cloudflare R2 (10 GB free, \$0 egress): **\$0.00** | Cloudflare R2: **\$0.00** |
| **HTTPS / TLS** | Caddy Let's Encrypt: **\$0.00** | Render Managed TLS: **\$0.00** |
| **Total Monthly Cost** | **\$5.00 – \$7.00 / mo** | **\$0.00 / mo** |

## Tradeoffs vs. Optimal Edition
- **No live PyTorch training on the server:** Run `run_taskforce.py` / `model/train.py` locally on your laptop, then run `python3 -m assay.storage push-champion` to push updated NumPy weights to Cloudflare R2.
- **No built-in Supabase Auth/Realtime:** Uses `ASSAY_API_KEY` Bearer token auth and Neon Free Postgres.
- **Zero-rewrite upgrade:** When you close your first design partner, switch to `deploy/profiles/optimal/` in 15 minutes using the exact same `S3ArtifactStore` and PostgreSQL schema.

## Quick Launch (Option A — \$5–\$7/mo Lightsail Singapore)
```bash
# 1. Create Neon Free DB (AWS Singapore ap-southeast-1) & run deploy/profiles/minimal/neon_schema.sql
# 2. Create Cloudflare R2 bucket (see setup_r2_bucket.md) & push champion weights
# 3. On Lightsail Singapore host:
sudo bash deploy/lightsail/bootstrap.sh
cp deploy/profiles/minimal/.env.example deploy/profiles/minimal/.env
# Fill secrets in deploy/profiles/minimal/.env
docker compose -f deploy/profiles/minimal/docker-compose.yml up -d --build
```
