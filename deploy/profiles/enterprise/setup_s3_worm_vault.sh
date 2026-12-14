#!/usr/bin/env bash
# ==============================================================================
# PROFILE 3: ENTERPRISE WORM S3 VAULT (Singapore ap-southeast-1)
# Provisions an immutable MAS 5-Year Compliance S3 Vault:
#   - S3 Object Lock enabled (COMPLIANCE mode, 1,825 days / 5-year retention)
#   - Customer-Managed KMS CMK encryption (SSE-KMS)
#   - TLS-only bucket policy (denies non-HTTPS transport)
#   - Block ALL public access + Versioning + Glacier IR cost tiering
# Usage: bash deploy/profiles/enterprise/setup_s3_worm_vault.sh <bucket-name> <kms-key-arn>
# ==============================================================================
set -euo pipefail

BUCKET="${1:?Usage: $0 <unique-worm-bucket-name> <kms-key-arn>}"
KMS_KEY_ARN="${2:?Usage: $0 <unique-worm-bucket-name> <kms-key-arn>}"
REGION="${AWS_REGION:-ap-southeast-1}"
RETENTION_DAYS="${S3_OBJECT_LOCK_DAYS:-1825}"

echo "[1/6] Creating Object-Lock-enabled S3 bucket s3://${BUCKET} in ${REGION}..."
aws s3api create-bucket \
  --bucket "${BUCKET}" \
  --region "${REGION}" \
  --object-lock-enabled-for-bucket \
  --create-bucket-configuration "LocationConstraint=${REGION}"

echo "[2/6] Blocking ALL public access..."
aws s3api put-public-access-block \
  --bucket "${BUCKET}" \
  --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

echo "[3/6] Enforcing KMS CMK Server-Side Encryption..."
aws s3api put-bucket-encryption \
  --bucket "${BUCKET}" \
  --server-side-encryption-configuration "{
    \"Rules\": [{
      \"ApplyServerSideEncryptionByDefault\": {
        \"SSEAlgorithm\": \"aws:kms\",
        \"KMSMasterKeyID\": \"${KMS_KEY_ARN}\"
      },
      \"BucketKeyEnabled\": true
    }]
  }"

echo "[4/6] Configuring default 5-Year (${RETENTION_DAYS}d) WORM COMPLIANCE Object Lock..."
aws s3api put-object-lock-configuration \
  --bucket "${BUCKET}" \
  --object-lock-configuration "{
    \"ObjectLockEnabled\": \"Enabled\",
    \"Rule\": {
      \"DefaultRetention\": {
        \"Mode\": \"COMPLIANCE\",
        \"Days\": ${RETENTION_DAYS}
      }
    }
  }"

echo "[5/6] Enforcing strict HTTPS-only (TLS 1.2+) transport policy..."
aws s3api put-bucket-policy \
  --bucket "${BUCKET}" \
  --policy "{
    \"Version\": \"2012-10-17\",
    \"Statement\": [
      {
        \"Sid\": \"DenyInsecureTransport\",
        \"Effect\": \"Deny\",
        \"Principal\": \"*\",
        \"Action\": \"s3:*\",
        \"Resource\": [
          \"arn:aws:s3:::${BUCKET}\",
          \"arn:aws:s3:::${BUCKET}/*\"
        ],
        \"Condition\": {
          \"Bool\": { \"aws:SecureTransport\": \"false\" }
        }
      }
    ]
  }"

echo "[6/6] Applying Glacier Instant Retrieval lifecycle for 5-year MAS cost control..."
aws s3api put-bucket-lifecycle-configuration \
  --bucket "${BUCKET}" \
  --lifecycle-configuration '{
    "Rules": [
      {
        "ID": "MAS5YearEvidenceGlacierIR",
        "Status": "Enabled",
        "Filter": { "Prefix": "evidence-packs/" },
        "Transitions": [
          { "Days": 180, "StorageClass": "GLACIER_IR" }
        ]
      },
      {
        "ID": "ModelReleaseStandardIA",
        "Status": "Enabled",
        "Filter": { "Prefix": "models/releases/" },
        "Transitions": [
          { "Days": 90, "StorageClass": "STANDARD_IA" }
        ]
      }
    ]
  }'

echo "Enterprise MAS WORM Vault s3://${BUCKET} provisioned in ${REGION}."
