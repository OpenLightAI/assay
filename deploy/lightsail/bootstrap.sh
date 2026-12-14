#!/usr/bin/env bash
# ==============================================================================
# AWS Lightsail (Ubuntu 24.04 LTS, Singapore ap-southeast-1) Bootstrap Script
# Provisions Docker, Compose plugin, UFW firewall, 2GB swap, and /opt/openlight
# ==============================================================================
set -euo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Please run as root (sudo bash deploy/lightsail/bootstrap.sh)" >&2
  exit 1
fi

echo "[1/5] Updating packages & installing Docker..."
apt-get update -y
apt-get install -y ca-certificates curl gnupg ufw fail2ban git

install -m 0755 -d /etc/apt/keyrings
if [[ ! -f /etc/apt/keyrings/docker.asc ]]; then
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
fi

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "${VERSION_CODENAME}") stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null

apt-get update -y
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker

echo "[2/5] Configuring 2GB swap file (prevents OOM during PyTorch training spikes)..."
if [[ ! -f /swapfile ]]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "[3/5] Hardening UFW firewall (allow SSH 22, HTTP 80, HTTPS 443 only)..."
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "[4/5] Enabling fail2ban for SSH protection..."
systemctl enable --now fail2ban

echo "[5/5] Creating deployment directory /opt/openlight..."
mkdir -p /opt/openlight
if id -u ubuntu >/dev/null 2>&1; then
  usermod -aG docker ubuntu
  chown -R ubuntu:ubuntu /opt/openlight
fi

cat <<'EOF'
==============================================================================
Lightsail Singapore host ready! Next steps:
  1. Clone repo into /opt/openlight (or git pull)
  2. Copy deploy/.env.production.example -> deploy/.env.production and fill secrets
  3. Point DNS A-record for your API_DOMAIN -> Lightsail Static IP
  4. Start the API + Caddy HTTPS proxy:
       cd /opt/openlight
       docker compose -f deploy/docker-compose.lightsail.yml up -d --build
  5. (Optional) Enable background Plan-of-Doom training daemon:
       docker compose -f deploy/docker-compose.lightsail.yml --profile taskforce up -d
==============================================================================
EOF
