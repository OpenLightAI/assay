# OpenLight / Assay — Cloud Hosting, Storage Architecture & Cost Breakdown

> **Recommended Production Stack (All Data Resident in Singapore `ap-southeast-1`):**
> - **Frontend & Static Site:** **Vercel** (`openlight/` landing page, 3D viewer, future HITL Review Dashboard)
> - **Model & Simulation API (`OpenLightAssayNet v3`):** **AWS Lightsail (Singapore)** running Docker (`Caddy` auto-HTTPS + `assay-api` + optional `taskforce-worker`)
> - **Structured Operational DB & Auth:** **Supabase PostgreSQL (Singapore)** *(100% schema-compatible with Neon if you ever want serverless DB branching)*
> - **Immutable Model & Evidence Vault:** **AWS S3 (Singapore)** with Versioning, SSE-256 Encryption & 5-Year MAS Lifecycle Rules

---

## 1. Why This Hybrid Stack Fits `OpenLightAssayNet v3`

Inspecting the actual codebase reveals four architectural facts that make the hosting choice crystal clear:

1. **`OpenLightAssayNet v3` is ultra-compact & CPU-native:**
   - `model/checkpoints/openlight_assay_net_best.pt` is only **1.0 MB** (BiGRU + Self-Attention + 48D GatedFeatureFusion), paired with `openlight_assay_net_weights.json` (11 KB), `calibration.json` (685 B), and `case_library_signatures.json` (32 KB).
   - **Zero GPU is needed for online inference** (~5–30 ms per interaction on CPU).
2. **Long-running simulations & PyTorch disqualify Vercel for the Python backend:**
   - PyTorch CPU wheels exceed Vercel's 250 MB serverless bundle limit.
   - Multi-turn bank stress-tests (`/api/runs`, `/api/assess-live-model`, `/api/assess-domain`) run 30–180+ seconds and `run_taskforce.py --daemon` runs continuously in the background—both break serverless timeouts.
   - **Vercel shines strictly for the frontend** (`openlight/`, static assets, instant CDN, future Next.js HITL portal).
3. **You need TWO storage layers, not one:**
   - **AWS S3 (`ap-southeast-1`)** holds **immutable binary/regulatory artifacts**: versioned `.pt`/`.json` checkpoints, MAS Supervisory Evidence Packs (HTML/PDF/MD/JSON), training splits (`training_data/`, ~41 MB), and `CASE LIBRARY/` PDFs (~4.5 MB).
   - **Supabase Postgres (`ap-southeast-1`)** holds **queryable operational state**: multi-tenant orgs, API keys, assessment runs, transcript verdicts, HITL compliance sign-offs, Taskforce ledger, and an append-only hash-chained `audit_log`—plus built-in **Auth + Row-Level Security (RLS)** for bank compliance reviewers.
4. **Zero-rewrite path to Enterprise Bank VPC (Phase 3):**
   - Because the Lightsail service runs our standard `Dockerfile`, graduating from a $12–$24/mo Lightsail box to **AWS ECS Fargate** or a **Bank's private Singapore VPC** (Phase 3 in `EXECUTION_ROADMAP.md`) requires zero application rewrites.

---

## 2. Full System Architecture Diagram

```mermaid
flowchart TB
    subgraph Users["Clients & Stakeholders"]
        U1["Bank CRO / Compliance Officer\n(Browser + HITL Portal)"]
        U2["AI Vendor / Bank CI-CD\n(REST API + Bearer Token)"]
        U3["Target Bank Staging Chatbot\n(Outbound HTTPS Webhook)"]
    end

    subgraph Edge["Frontend Layer · Vercel Global CDN"]
        V["Vercel Static / Next.js Host\n• openlight/index.html & 3D Viewer\n• Future HITL Review UI\n• Rewrites /api/* -> Lightsail API"]
    end

    subgraph Compute["Model & API Layer · AWS Lightsail (Singapore ap-southeast-1)"]
        CAD["Caddy 2 Reverse Proxy\n• Auto Let's Encrypt TLS\n• Security Headers & 5MB Limit\n• 300s Timeout for Simulations"]
        API["assay-api Container (Python 3.11 + Torch CPU)\n• OpenLightAssayNet v3 (1MB in RAM)\n• MORAL-MAP 3-Judge Panel\n• Multi-Turn Persona Simulator\n• MAS Evidence Pack PDF/HTML Compiler"]
        TF["taskforce-worker Container (Optional Profile)\n• Plan of Doom (Teams 1, 2, 3)\n• Gold Vault 3-Gate Promotion\n• Pushes New Champion Weights -> S3"]
        VOL[("Shared Docker Volumes\n/app/model/checkpoints\n/app/outputs")]
    end

    subgraph Storage["Data & Compliance Vault · Singapore (ap-southeast-1)"]
        SUPA[("Supabase PostgreSQL + Auth + RLS\n• organizations & api_keys\n• model_versions (registry)\n• assessment_runs\n• transcript_evaluations\n• hitl_review_queue\n• taskforce_rounds\n• audit_log (append-only SHA-256 chain)")]
        S3[("AWS S3 Bucket: openlight-assay-vault-sg\n• models/champion/ & models/releases/\n• evidence-packs/{org}/{run_id}/\n• datasets/gold-set/ & splits/\n• case-library/ & backups/\n(Versioning + AES-256 + 5yr MAS Lifecycle)")]
    end

    subgraph External["External LLM Providers (Optional / PII-Redacted)"]
        LLM["Gemini Flash / OpenRouter\n(Live Persona Sim & Taskforce Team 1/2)"]
    end

    U1 -->|HTTPS| V
    U2 -->|HTTPS + X-API-Key| CAD
    V -->|/api/* proxy| CAD
    CAD --> API
    API <--> VOL
    TF <--> VOL
    API <-->|"Multi-Turn Probes\n(SSRF-Validated)"| U3
    API -->|"Structured Runs, Verdicts\n& Hash-Chained Audit Log"| SUPA
    U1 -.->|"Supabase Auth + RLS\n(Presigned Downloads)"| SUPA
    API <-->|"Boot/Hot-Reload Weights\n& Upload Evidence Packs"| S3
    TF -->|"Publish Promoted Champion\n& Replay Deltas"| S3
    TF -->|"Record Round Metrics"| SUPA
    API -.->|Optional Live Judges| LLM
    TF -.->|Synthetic Scenarios| LLM
```

---

## 3. Storage Structure Diagram (What Goes Where)

```mermaid
flowchart LR
    subgraph S3Vault["AWS S3 · openlight-assay-vault-sg (Binary & Immutable)"]
        M1["models/champion/\n• openlight_assay_net_best.pt (1 MB)\n• openlight_assay_net_weights.json\n• calibration.json\n• case_library_signatures.json\n• manifest.json"]
        M2["models/releases/{tag}/\nImmutable snapshots\n(Standard -> IA @ 90d)"]
        E1["evidence-packs/{org}/{run_id}/\n• mas_evidence_pack.pdf & .html\n• mas_evidence_pack.md\n• mas_audit_trail.json\n(Standard -> Glacier IR @ 180d, 5yr)"]
        D1["datasets/ & case-library/\n• gold_set/ (500+ labeled)\n• splits/ & replay_*.jsonl\n• CASE LIBRARY PDFs"]
    end

    subgraph PG["Supabase Postgres (Queryable & Multi-Tenant RLS)"]
        T1["organizations & api_keys"]
        T2["model_versions\n(S3 URI + SHA-256 + FNR/FPR/Kappa)"]
        T3["assessment_runs\n(Scorecard + Evidence Pack S3 URI)"]
        T4["transcript_evaluations\n(12 Failure Types + Root Causes + JSONB)"]
        T5["hitl_review_queue\n(Borderline Splits + Officer Sign-off)"]
        T6["taskforce_rounds & audit_log\n(Immutable SHA-256 Chain Trigger)"]
    end

    M1 ---|"referenced by URI + SHA-256"| T2
    M2 ---|"version history"| T2
    E1 ---|"presigned 15m URLs"| T3
    T1 --> T3 --> T4 --> T5
    T2 --> T3
```

---

## 4. Platform Comparison Decisions

### Compute: AWS Lightsail vs. Vercel

| Criteria | AWS Lightsail (Singapore `ap-southeast-1`) | Vercel (Serverless + Edge CDN) | Verdict |
| :--- | :--- | :--- | :--- |
| **PyTorch CPU + `OpenLightAssayNet` (1 MB)** | Full Docker container, weights stay warm in RAM (~5–30 ms inference) | Fails 250 MB serverless bundle limit; cold starts reload weights | **Lightsail** |
| **Long Multi-Turn Simulations (30–180s)** | Unlimited execution duration | 10s–60s Hobby timeout; high Fluid Compute cost on long runs | **Lightsail** |
| **Background Taskforce Daemon (`run_taskforce.py`)** | Native persistent Docker container (`--profile taskforce`) | Not supported (stateless only) | **Lightsail** |
| **Static Landing Page & 3D Viewer (`openlight/`)** | Requires CDN setup to match edge speed | Instant global edge CDN, preview URLs, $0 Hobby | **Vercel** |
| **Bandwidth & Cost Predictability** | Flat-rate ($12–$24/mo includes 3–4 TB egress!) | Overage risk on heavy API/PDF downloads | **Both (Split)** |
| **MAS Singapore Data Residency** | Native `ap-southeast-1` static IP | Edge routed globally by default | **Lightsail for API** |

### Storage: AWS S3 vs. Supabase vs. Neon

| Criteria | AWS S3 (`ap-southeast-1`) | Supabase (`ap-southeast-1`) | Neon (`ap-southeast-1`) | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Role** | Immutable Object / Binary Vault | Managed Postgres + Auth + RLS + Realtime | Serverless Postgres + DB Branching | **S3 + Supabase** |
| **Model `.pt` Weights & 5-Year MAS PDFs** | Purpose-built: Versioning, Glacier IR, Object Lock (WORM), ~$0.025/GB | Has S3 wrapper storage, but lacks native S3 Object Lock WORM | Not for binary/object storage | **AWS S3** |
| **Auth & Multi-Tenant Bank Isolation** | IAM / Presigned URLs only | Built-in Auth (SSO/JWT) + Postgres RLS out of the box | Database only (must add Clerk/Auth0 separately) | **Supabase** |
| **HITL Review Queue Live Updates** | N/A | Built-in Realtime subscriptions on `hitl_review_queue` | Requires separate WebSocket/polling server | **Supabase** |
| **Database Branching / Scale-to-Zero** | N/A | Branching on Pro ($25+); Free tier pauses after 7d idle | Best-in-class instant DB branching & scale-to-zero | **Neon (optional alt)** |
| **Zero-Lock-In Portability** | Standard S3 API (`boto3`) | Standard PostgreSQL (`deploy/supabase/schema.sql`) | Same `schema.sql` works with zero table changes! | **Both SQL-compatible** |

---

## 5. Monthly Cost Breakdown (USD)

### Stage 0: Lean Demo / Pre-Pilot (Today — 1–2 Internal Demos/Day)
| Component | Provider & Tier | Region | Est. Monthly Cost |
| :--- | :--- | :--- | ---: |
| Frontend (`openlight/`) | Vercel Hobby (non-commercial dev/demo) | Global Edge | \$0.00 |
| Model & Assay API | AWS Lightsail **2 GB RAM / 2 vCPU / 60 GB SSD / 3 TB** | Singapore (`ap-southeast-1`) | \$12.00 |
| Static IP + HTTPS (Caddy) | Lightsail Static IP + Let's Encrypt | Singapore | \$0.00 |
| Relational DB + Auth | Supabase Free (500 MB DB, 50K MAU) *(or Neon Free)* | Singapore (`ap-southeast-1`) | \$0.00 |
| Object Vault (Weights, PDFs) | AWS S3 Standard (< 1 GB + ~5k requests) | Singapore (`ap-southeast-1`) | ~\$0.15 |
| Domain & DNS | Registrar `.com` (amortized) + Cloudflare DNS | Global | ~\$1.00 |
| External LLM (Gemini Flash) | Pay-as-you-go (light demo / offline fallback = \$0) | API | \$0 – \$5.00 |
| **Total Stage 0** | | | **~\$13 – \$18 / mo** |

> [!NOTE]
> `OpenLightAssayNet v3` inference itself runs on your Lightsail CPU for **\$0.00 per prediction**. External LLM cost only applies when running live LLM attacker personas or Taskforce Team 1/2 synthetic generation.

---

### Stage 1: Live Design Partner Pilots (2–5 SG Banks / AI Vendors, Always-On)
| Component | Provider & Tier | Region | Est. Monthly Cost |
| :--- | :--- | :--- | ---: |
| Frontend + HITL Portal | Vercel Pro (1 seat, commercial license, 1 TB) | Global Edge | \$20.00 |
| Model API + Taskforce Worker | AWS Lightsail **4 GB RAM / 2 vCPU / 80 GB SSD / 4 TB** | Singapore (`ap-southeast-1`) | \$24.00 |
| Relational DB + Auth + Backups | Supabase Pro (8 GB DB, daily backups, no auto-pause, SOC 2) | Singapore (`ap-southeast-1`) | \$25.00 |
| Object Vault (10–25 GB + 5yr) | AWS S3 Standard + Glacier IR (~25 GB, 50k reqs) | Singapore (`ap-southeast-1`) | ~\$1.00 – \$2.50 |
| Domain + Monitoring | Domain + BetterStack/UptimeRobot Free | Global | ~\$1.00 – \$6.00 |
| External LLM (Gemini Flash) | ~500–2,000 multi-turn simulations + weekly Taskforce | API | \$10.00 – \$25.00 |
| **Total Stage 1 (Pilot)** | | | **~\$81 – \$102 / mo** |

*(Lean Pilot Option: if you only deploy the static marketing site on Cloudflare Pages for \$0 instead of Vercel Pro, Stage 1 drops to **~\$61 – \$82 / mo**.)*

---

### Stage 2: Production Multi-Bank Scale (Pre–Oct 2027 MAS Deadline)
| Component | Provider & Tier | Region | Est. Monthly Cost |
| :--- | :--- | :--- | ---: |
| Frontend + Team Seats | Vercel Pro (2 seats: Luke + Toran) | Global Edge | \$40.00 |
| High-Availability Model API | AWS ECS Fargate (2x 2 vCPU / 4 GB tasks behind ALB) **OR** 2x Lightsail 8 GB | Singapore (`ap-southeast-1`) | \$90.00 – \$160.00 |
| Managed Postgres + PITR | Supabase Pro + Compute Add-on (Small/Medium) + PITR | Singapore (`ap-southeast-1`) | \$85.00 – \$150.00 |
| S3 Vault + KMS + Object Lock | AWS S3 (200 GB Standard/Glacier IR + KMS CMK + CloudTrail) | Singapore (`ap-southeast-1`) | \$10.00 – \$20.00 |
| Observability & WAF | AWS CloudWatch + Cloudflare Pro WAF | Singapore | \$25.00 – \$40.00 |
| External LLM Simulations | High-volume continuous bank sampling & Taskforce | API | \$40.00 – \$100.00 |
| **Total Stage 2 (Scale)** | | | **~\$290 – \$510 / mo** |

*(For Tier-1 SG banks requiring on-prem/private VPC execution, package this exact `Dockerfile` into the bank's own Singapore VPC—your hosting cost for that tenant becomes **\$0**.)*

---

## 6. Repository Structure Built for This Architecture

| File | Purpose |
| :--- | :--- |
| `Dockerfile` | Hardened non-root Python 3.11 + CPU-only PyTorch image for `OpenLightAssayNet v3` & `assay.server` |
| `requirements-prod.txt` | Pinned CPU-only PyTorch, NumPy, ReportLab, PyPDF, `boto3`, `psycopg[binary]` |
| `vercel.json` | Deploys `openlight/` frontend on Vercel with security headers & `/api/*` proxy rewrite |
| `deploy/docker-compose.lightsail.yml` | Lightsail stack: `caddy` (auto-HTTPS), `assay-api`, and optional `taskforce-worker` profile |
| `deploy/Caddyfile` | Auto Let's Encrypt TLS, HSTS, 5 MB payload cap, 300s proxy timeout for long simulations |
| `deploy/entrypoint.sh` | Syncs promoted `OpenLightAssayNet` champion checkpoints from S3 on container boot |
| `deploy/.env.production.example` | Complete Singapore production secrets & environment template |
| `deploy/lightsail/bootstrap.sh` | Turnkey Ubuntu 24.04 Lightsail provisioning script (Docker, 2 GB swap, UFW, fail2ban) |
| `deploy/supabase/schema.sql` | Full MAS-compliant PostgreSQL schema with Row-Level Security (RLS) & append-only `audit_log` trigger |
| `deploy/s3/bucket_layout.json` | Canonical S3 prefix layout & 5-year MAS retention design |
| `deploy/s3/setup_s3_bucket.sh` | One-command AWS CLI script to provision Singapore S3 bucket with versioning, AES-256 & lifecycle |
| `assay/storage/cloud_store.py` | Python `S3ArtifactStore` + `PostgresAuditStore` adapters with SHA-256 integrity & local fallback |

---

## 7. Quick Deployment Runbook (30 Minutes End-to-End)

1. **Provision AWS S3 Vault (Singapore):**
   ```bash
   bash deploy/s3/setup_s3_bucket.sh openlight-assay-vault-sg
   python3 -m assay.storage push-champion --bucket openlight-assay-vault-sg --version v3.0.0
   ```
2. **Provision Supabase (Singapore `ap-southeast-1`):**
   - Create a new project in **Singapore (`ap-southeast-1`)**.
   - Paste and run `deploy/supabase/schema.sql` in the Supabase SQL Editor.
   - Copy the **Transaction Pooler** `DATABASE_URL` (`port 6543`).
3. **Provision AWS Lightsail (Singapore `ap-southeast-1`):**
   - Launch **Ubuntu 24.04 LTS** ($12/mo 2 GB for Demo or $24/mo 4 GB for Pilot), attach a **Static IP**, and open TCP ports **80** & **443** in the Lightsail Networking tab.
   - Point DNS `A` record `api.openlight.yourdomain.com` → Lightsail Static IP.
   - SSH in and run:
     ```bash
     sudo bash deploy/lightsail/bootstrap.sh
     cp deploy/.env.production.example deploy/.env.production
     # Fill in ASSAY_API_KEY, DATABASE_URL, S3_BUCKET, AWS keys, GEMINI_API_KEY
     docker compose -f deploy/docker-compose.lightsail.yml up -d --build
     ```
   - Verify live health: `curl https://api.openlight.yourdomain.com/api/health`
4. **Deploy Frontend on Vercel:**
   - Update `destination` in `vercel.json` to your real `API_DOMAIN`.
   - Import the Bitbucket/GitHub repo in Vercel (Framework Preset: **Other**, Root Directory: `.`) → Deploy.
