# Setting Up Cloudflare R2 (\$0/mo) + Cloudflare Pages (\$0/mo)

## 1. Cloudflare R2 Object Vault (\$0/mo up to 10 GB · \$0 Egress Fees)
1. In the Cloudflare Dashboard, open **R2 Object Storage** → **Create bucket** → name it `openlight-assay-r2` (location hint: **Asia-Pacific / APAC**).
2. Click **Manage R2 API Tokens** → **Create API Token** with **Object Read & Write** scoped only to `openlight-assay-r2`.
3. Copy your:
   - `AWS_ACCESS_KEY_ID` (R2 Access Key ID)
   - `AWS_SECRET_ACCESS_KEY` (R2 Secret Access Key)
   - `S3_ENDPOINT_URL`: `https://<YOUR_ACCOUNT_ID>.r2.cloudflarestorage.com`
4. Push your distilled OpenLightAssayNet weights from your laptop:
   ```bash
   export AWS_REGION=auto
   export S3_BUCKET=openlight-assay-r2
   export S3_ENDPOINT_URL=https://<YOUR_ACCOUNT_ID>.r2.cloudflarestorage.com
   export AWS_ACCESS_KEY_ID=...
   export AWS_SECRET_ACCESS_KEY=...
   python3 -m assay.storage push-champion --version v3-minimal-001
   ```

## 2. Cloudflare Pages Frontend (\$0/mo · Unlimited Bandwidth · Commercial OK)
1. Connect your Git repo in **Workers & Pages** → **Pages** → **Create project**.
2. Build settings:
   - Framework preset: **None**
   - Build command: *(leave empty)*
   - Build output directory: `openlight`
3. Attach your custom domain (`openlight.yourdomain.com`) — automatic HTTPS included for \$0.
