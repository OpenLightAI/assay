# Profile 3 — Enterprise / Sovereign Bank VPC Edition

> **Best for:** Tier-1 Singapore Banks & Insurers (DBS, OCBC, UOB, Standard Chartered, Singlife, Prudential SG) requiring **zero-trust private VPC execution**, **5-year immutable MAS Evidence Packs (WORM)**, **KMS CMK encryption**, and **SOC 2 / MAS TRM compliance** ahead of the **7 October 2027 MAS deadline**.

## Two Deployment Modes Using the Exact Same Image
1. **Managed Multi-Bank SaaS (~\$290–\$450/mo):** AWS ECS Fargate (2+ AZs in `ap-southeast-1`) behind ALB + AWS WAF, backed by AWS RDS Postgres Multi-AZ (or Supabase Team PrivateLink) and S3 WORM Vault.
2. **Customer-Hosted Sovereign VPC (\$0 host cost to OpenLight):** Deliver the Helm chart (`deploy/profiles/enterprise/helm/`) + Docker image (`Dockerfile`) directly into the bank's private EKS/AKS/GKE Singapore VPC. Bank staging chatbots never cross the public internet.

## Enterprise Security Controls Mapped to MAS TRM & AI Risk Management
- **Non-Root Read-Only Container:** UID `10001`, `readOnlyRootFilesystem: true`, Linux capabilities `drop: ["ALL"]`.
- **Immutable 5-Year MAS Evidence Vault:** S3 Object Lock in `COMPLIANCE` mode (`1,825` days) — neither admins nor attackers can delete or alter a supervisory Evidence Pack (`setup_s3_worm_vault.sh`).
- **Cryptographic Audit Chain:** Every assessment run & HITL officer override is SHA-256 hash-chained in Postgres with a database trigger blocking `UPDATE`/`DELETE`.
- **Air-Gapped Support:** Omit `GEMINI_API_KEY` to run 100% locally inside the bank's VPC using `OpenLightAssayNet v3` with zero external API egress.

## Monthly Cost Breakdown (Managed Multi-Bank SaaS in `ap-southeast-1`)
| Component | Specification | Est. Cost / mo |
| :--- | :--- | ---: |
| Compute (AWS ECS Fargate) | 2x tasks (2 vCPU / 4 GB RAM) across 2 SG AZs + ALB | \$115 – \$160 |
| Database (AWS RDS Multi-AZ) | `db.t4g.medium` Postgres Multi-AZ + PITR + KMS *(or Supabase Team)* | \$110 – \$150 |
| S3 WORM Vault + KMS + CloudTrail | 200 GB Standard/Glacier IR + KMS CMK + audit logs | \$15 – \$25 |
| Frontend + WAF | Vercel Pro (2 seats) + AWS WAF / Cloudflare Pro | \$60 – \$80 |
| **Total Managed SaaS** | | **~\$300 – \$415 / mo** |
| **Total Bank Private-VPC Deployment** | *(Runs in customer's AWS/Azure/GCP account)* | **\$0 / mo to OpenLight** |

## Quick Launch
```bash
# 1. Provision immutable 5-year MAS WORM S3 Vault
bash deploy/profiles/enterprise/setup_s3_worm_vault.sh openlight-assay-worm-vault-sg <KMS_KEY_ARN>

# 2. Deploy to AWS ECS Fargate (Singapore):
#    Push image to ECR & register deploy/profiles/enterprise/ecs-task-definition.json

# 3. OR deploy into a Bank's Private Kubernetes VPC via Helm:
helm upgrade --install openlight-assay deploy/profiles/enterprise/helm \
  --namespace mas-ai-governance --create-namespace \
  --set image.repository=<bank-registry>/openlight-assay \
  --set image.tag=v3.0.0
```
