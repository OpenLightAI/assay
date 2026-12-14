# OpenLight / Assay — Side-by-Side Hosting Editions Comparison

All three editions run the **exact same `assay/` codebase** and switch seamlessly via `ASSAY_PROFILE` + environment variables (`deploy/select_profile.sh`).

## 1. Master Comparison Matrix

| Dimension | Profile 2: **Price-Minimal** (`minimal`) | Profile 1: **Optimal** (`optimal`) | Profile 3: **Enterprise / Bank VPC** (`enterprise`) |
| :--- | :--- | :--- | :--- |
| **Target Stage** | Bootstrapped MVP, Investor & Pitch Demos | Active Pilots (2–5 SG Banks / AI Vendors) | Tier-1 Banks, Insurers, Pre–Oct 2027 MAS Audit |
| **Monthly Infra Cost** | **\$5 – \$7 / mo** *(or **\$0/mo** on Render Free)* | **~\$61 – \$82 / mo** *(+\$10–\$25 optional LLM)* | **~\$300 – \$415 / mo SaaS** *(or **\$0/mo** in Bank VPC)* |
| **Frontend Host** | Cloudflare Pages (**\$0**, unlimited BW) | Vercel Pro (**\$20**) or CF Pages (**\$0**) | Vercel Pro (**\$40**) or Private Bank ALB + WAF |
| **Model Runtime** | **Pure NumPy** (`Dockerfile.minimal`, **~65 MB RAM**, ~120 MB image, NO PyTorch) | **PyTorch CPU** (`Dockerfile`, ~600 MB RAM, ~700 MB image) | **PyTorch CPU** hardened (`readOnlyRootFilesystem`, non-root UID `10001`) |
| **Compute Host (SG)** | AWS Lightsail 512 MB (**\$5**) / 1 GB (**\$7**) or Render Free (**\$0**) | AWS Lightsail 4 GB / 2 vCPU / 4 TB (**\$24**) | AWS ECS Fargate Multi-AZ (2+ tasks) **or** Bank K8s Helm Chart |
| **PostgreSQL DB (SG)** | **Neon Free** (`ap-southeast-1`, **\$0**, auto-wakes) | **Supabase Pro** (`ap-southeast-1`, **\$25**, Auth + RLS + Realtime) | **AWS RDS Postgres Multi-AZ** (PrivateLink + KMS + PITR) |
| **Object Vault (SG/APAC)** | **Cloudflare R2** (**\$0** for 10 GB, **\$0 egress**) | **AWS S3** (`ap-southeast-1`, **~\$1–\$2**, Versioning + 5yr Glacier IR) | **AWS S3 + KMS CMK + Object Lock WORM** (`COMPLIANCE`, 5yr) |
| **Continuous Taskforce Daemon** | Offline (train on laptop → `push-champion` to R2) | Built-in (`--profile taskforce` container on Lightsail) | Dedicated ECS Scheduled Task / K8s CronJob |
| **Cold Starts** | None on Lightsail \$5–\$7 *(~25s on Render \$0)* | **Zero cold starts** (always warm in RAM) | **Zero cold starts** (Multi-AZ HPA 2–8 replicas) |
| **Built-in HITL User Auth & RLS** | API Key only (add Auth later) | **Included out of the box** (Supabase Auth + RLS) | Enterprise SSO / IAM / Private VPC + RLS |
| **Air-Gapped / Zero Public Egress** | No | Optional | **Yes** (Helm chart runs 100% inside Bank VPC) |

---

## 2. Architecture & Migration Path

```mermaid
flowchart LR
    A["Profile 2: minimal\n$0 - $7 / mo\n(CF Pages + Lightsail 512MB/1GB\n+ Neon Free + Cloudflare R2)"] -->|"Trigger: First Paid Pilot\nor Need HITL Auth / Taskforce"| B["Profile 1: optimal\n$61 - $82 / mo\n(Vercel + Lightsail 4GB SG\n+ Supabase Pro + AWS S3)"]
    B -->|"Trigger: Tier-1 Bank Infosec\nor Private VPC Requirement"| C["Profile 3: enterprise\n$300+/mo SaaS or $0 Bank VPC\n(ECS Fargate / Helm Chart\n+ RDS Multi-AZ + S3 WORM)"]
```

### Zero-Rewrite Upgrade Triggers
- **Start on `minimal` (\$5–\$7/mo)** today while pitching and running early demos — your Neon schema and Cloudflare R2 bucket use the exact same Postgres SQL and S3 API as `optimal`.
- **Upgrade to `optimal` (~\$61–\$82/mo)** the day you onboard your first paying pilot or need compliance officers logging into the HITL review queue (Supabase Auth + RLS) and automated nightly Plan-of-Doom training.
- **Upgrade to `enterprise`** when a Tier-1 bank's Infosec/MRM team asks for S3 WORM Compliance Mode (5-year immutable MAS evidence), KMS Customer-Managed Keys, Multi-AZ HA, or private VPC deployment via the Helm chart (`deploy/profiles/enterprise/helm/`).
