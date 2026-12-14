#!/usr/bin/env bash
# ==============================================================================
# Provisions the OpenLight / Assay S3 Object Vault in Singapore (ap-southeast-1)
# Enforces: Block Public Access, Versioning, SSE-S3 Encryption, 5-Year MAS Lifecycle
# Usage: bash deploy/s3/setup_s3_bucket.sh openlight-assay-vault-sg
# ==============================================================================
set -euo pipefail

BUCKET="${1:?Usage: $0 <unique-s3-bucket-name>}"
REGION="${AWS_REGION:-ap-southeast-1}"

echo "[1/5] Creating S3 bucket s3://${BUCKET} in ${REGION} (Singapore)..."
aws s3api create-bucket \
  --bucket "${BUCKET}" \
  --region "${REGION}" \
  --create-bucket-configuration "LocationConstraint=${REGION}"

echo "[2/5] Blocking ALL public access..."
aws s3api put-public-access-block \
  --bucket "${BUCKET}" \
  --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

echo "[3/5] Enabling bucket versioning (protects model checkpoints & audit trails)..."
aws s3api put-bucket-versioning \
  --bucket "${BUCKET}" \
  --versioning-configuration Status=Enabled

echo "[4/5] Enabling default AES-256 server-side encryption..."
aws s3api put-bucket-encryption \
  --bucket "${BUCKET}" \
  --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": { "SSEAlgorithm": "AES256" },
      "BucketKeyEnabled": true
    }]
  }'

echo "[5/5] Applying MAS 5-year cost-optimized lifecycle rules..."
aws s3api put-bucket-lifecycle-configuration \
  --bucket "${BUCKET}" \
  --lifecycle-configuration '{
    "Rules": [
      {
        "ID": "ArchiveEvidencePacksForMAS5YearRetention",
        "Status": "Enabled",
        "Filter": { "Prefix": "evidence-packs/" },
        "Transitions": [
          { "Days": 180, "StorageClass": "GLACIER_IR" }
        ]
      },
      {
        "ID": "TierHistoricalModelReleasesAndSplits",
        "Status": "Enabled",
        "Filter": { "Prefix": "models/releases/" },
        "Transitions": [
          { "Days": 90, "StorageClass": "STANDARD_IA" }
        ]
      },
      {
        "ID": "ExpireIncompleteMultipartUploads",
        "Status": "Enabled",
        "Filter": { "Prefix": "" },
        "AbortIncompleteMultipartUpload": { "DaysAfterInitiation": 7 }
      }
    ]
  }'

echo "S3 Vault s3://${BUCKET} provisioned successfully in ${REGION}."
echo "Next: upload initial champion checkpoints with:"
echo "  python3 -m assay.storage push-champion --bucket ${BUCKET}"
