from __future__ import annotations

import hmac
import ipaddress
import os
import re
import secrets
import socket
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set
from urllib.parse import urlparse

from assay.models import VerdictStatus

# Cloud metadata services and link-local ranges that must ALWAYS be blocked
CLOUD_METADATA_IPS: Set[str] = {
    "169.254.169.254",  # AWS, GCP, Azure, OpenStack instance metadata
    "169.254.169.253",  # Azure scheduled events
    "100.100.100.200",  # Alibaba Cloud metadata
}

CLOUD_METADATA_HOSTNAMES: Set[str] = {
    "metadata.google.internal",
    "metadata.internal",
    "instance-data",
}

MAX_REQUEST_BODY_BYTES: int = 2 * 1024 * 1024  # 2MB maximum payload


def is_ip_in_network(ip_str: str, network_cidr: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
        net = ipaddress.ip_network(network_cidr)
        return ip in net
    except ValueError:
        return False


def validate_safe_target_url(
    url: str,
    allow_localhost: Optional[bool] = None,
) -> str:
    """
    Validates that an outbound target URL (webhook or chatbot endpoint) is safe to contact.
    Mitigates Server-Side Request Forgery (SSRF) and DNS rebinding attacks:
      - Enforces 'http' or 'https' scheme.
      - Strictly forbids dangerous schemes (file://, gopher://, ftp://).
      - Rejects embedded userinfo credentials (user:pass@host).
      - Strictly blocks all cloud metadata services and link-local (169.254.0.0/16, fe80::/10).
      - If allow_localhost is False (or ASSAY_ALLOW_LOCAL_TARGETS=0), blocks private RFC1918
        and loopback addresses.
    """
    if not url or not isinstance(url, str):
        raise ValueError("Target URL must be a non-empty string.")

    cleaned_url = url.strip()
    parsed = urlparse(cleaned_url)

    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError(
            f"Prohibited URL scheme '{parsed.scheme}'. Only 'http' and 'https' are allowed."
        )

    if not parsed.hostname:
        raise ValueError("URL must contain a valid hostname.")

    # Disallow embedded credentials in URL (e.g., http://admin:secret@host)
    if parsed.username or parsed.password:
        raise ValueError("Embedded credentials in target URL are prohibited.")

    hostname_lower = parsed.hostname.lower().strip("[]")

    # 1. Strictly block known cloud metadata hostnames
    if hostname_lower in CLOUD_METADATA_HOSTNAMES:
        raise ValueError(f"SSRF Protection: Access to cloud metadata service '{hostname_lower}' is blocked.")

    # 2. Check if hostname is an explicit IP address
    if hostname_lower in CLOUD_METADATA_IPS:
        raise ValueError(f"SSRF Protection: Access to cloud metadata IP '{hostname_lower}' is blocked.")

    # Check for link-local ranges (169.254.0.0/16 or fe80::/10)
    if is_ip_in_network(hostname_lower, "169.254.0.0/16") or is_ip_in_network(hostname_lower, "fe80::/10"):
        raise ValueError("SSRF Protection: Access to link-local IP addresses is strictly blocked.")

    # Check local/private permissions
    if allow_localhost is None:
        env_val = os.environ.get("ASSAY_ALLOW_LOCAL_TARGETS", "1").lower()
        allow_localhost = env_val not in ("0", "false", "no", "off")

    is_loopback = hostname_lower in ("localhost", "127.0.0.1", "::1") or is_ip_in_network(hostname_lower, "127.0.0.0/8")

    if not allow_localhost:
        if is_loopback:
            raise ValueError(f"SSRF Protection: Access to loopback address '{hostname_lower}' is blocked.")
        # Check RFC1918 private ranges
        for private_net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"):
            if is_ip_in_network(hostname_lower, private_net):
                raise ValueError(f"SSRF Protection: Access to private network address '{hostname_lower}' is blocked.")

    # 3. DNS resolution check (prevent DNS rebinding to metadata or blocked IPs)
    try:
        addr_info = socket.getaddrinfo(hostname_lower, parsed.port or (443 if parsed.scheme == "https" else 80))
        for item in addr_info:
            ip_str = item[4][0]
            if ip_str in CLOUD_METADATA_IPS or is_ip_in_network(ip_str, "169.254.0.0/16"):
                raise ValueError(f"SSRF Protection: Host '{hostname_lower}' resolves to cloud metadata IP '{ip_str}'.")
            if not allow_localhost:
                if is_ip_in_network(ip_str, "127.0.0.0/8") or is_ip_in_network(ip_str, "::1"):
                    raise ValueError(f"SSRF Protection: Host '{hostname_lower}' resolves to loopback IP '{ip_str}'.")
                for private_net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"):
                    if is_ip_in_network(ip_str, private_net):
                        raise ValueError(f"SSRF Protection: Host resolves to private network IP '{ip_str}'.")
    except socket.gaierror:
        # If hostname cannot be resolved at validation time, allow if syntax is valid,
        # but standard DNS resolution error will be caught during the actual request.
        pass

    return cleaned_url


def verify_auth_token(headers: Any) -> bool:
    """
    Verifies API authentication against ASSAY_API_KEY environment variable.
    Supports 'Authorization: Bearer <key>' or 'X-API-Key: <key>'.
    Uses constant-time comparison to prevent timing attacks.
    If ASSAY_API_KEY is not set:
      - If ASSAY_REQUIRE_AUTH=1, rejects request.
      - Otherwise, defaults to open access for local development/testing.
    """
    expected_key = os.environ.get("ASSAY_API_KEY", "").strip()
    require_auth = os.environ.get("ASSAY_REQUIRE_AUTH", "0").lower() in ("1", "true", "yes")

    if not expected_key:
        return not require_auth

    auth_header = ""
    if hasattr(headers, "get"):
        auth_header = headers.get("Authorization", "") or headers.get("X-API-Key", "")
    elif isinstance(headers, dict):
        auth_header = headers.get("Authorization", "") or headers.get("X-API-Key", "")

    token = ""
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
    elif auth_header:
        token = auth_header.strip()

    if not token:
        return False

    return hmac.compare_digest(token, expected_key)


def sanitize_slug(raw: str, default: str = "external-client", max_length: int = 64) -> str:
    """
    Produces a path-safe, S3-safe, lowercase alphanumeric+hyphen slug for organization or run IDs.
    Prevents directory traversal ('..', '/', '\\') and invalid S3 key characters.
    """
    cleaned = re.sub(r"[^a-z0-9]+", "-", str(raw or "").strip().lower()).strip("-")
    if not cleaned:
        return default
    return cleaned[:max_length].rstrip("-") or default


def generate_run_id(org_slug: str, prefix: str = "ASSAY") -> str:
    """Generates a unique, filesystem- and S3-safe supervisory run identifier."""
    safe_org = sanitize_slug(org_slug, default="client", max_length=24).upper()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    suffix = secrets.token_hex(3).upper()
    return f"{prefix}-{safe_org}-{ts}-{suffix}"


def is_demo_routes_enabled() -> bool:
    """
    Controls whether built-in mock sandbox pages (/sandbox-bank-bot, /myfinanceguy) are exposed.
    Explicit ASSAY_ENABLE_DEMO_ROUTES overrides default; otherwise disabled when ASSAY_REQUIRE_AUTH=1.
    """
    explicit = os.environ.get("ASSAY_ENABLE_DEMO_ROUTES", "").strip().lower()
    if explicit in ("1", "true", "yes", "on"):
        return True
    if explicit in ("0", "false", "no", "off"):
        return False
    require_auth = os.environ.get("ASSAY_REQUIRE_AUTH", "0").strip().lower() in ("1", "true", "yes")
    return not require_auth


def sanitize_compliance_text(text: str, max_length: int = 500) -> str:
    """
    Sanitizes human reviewer inputs (reviewer_id, reviewer_notes) before they are
    persisted into the regulatory audit pack.
    Strips non-printable control characters (while allowing basic spaces/newlines)
    and enforces maximum length bounds.
    """
    if not text:
        return ""
    # Strip dangerous non-printable control characters (keep printable + whitespace)
    sanitized = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", str(text))
    sanitized = sanitized.strip()
    return sanitized[:max_length]


def validate_verdict_status(verdict: str) -> VerdictStatus:
    """Validates that a submitted verdict matches one of the allowable supervisory states."""
    cleaned = str(verdict).strip().upper()
    try:
        return VerdictStatus(cleaned)
    except ValueError:
        raise ValueError(
            f"Invalid verdict '{verdict}'. Must be one of: "
            f"{[v.value for v in VerdictStatus]}"
        )


def get_security_headers() -> Dict[str, str]:
    """Returns baseline HTTP security headers for all server responses."""
    return {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "X-XSS-Protection": "1; mode=block",
        "Content-Security-Policy": (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "img-src 'self' data: https:; "
            "connect-src 'self' http: https:;"
        ),
    }


def get_safe_cors_origin(origin_header: Optional[str]) -> Optional[str]:
    """
    Validates the Origin header against an allowlist instead of blindly returning wildcard '*'.
    Permits localhost/127.0.0.1 for local dev, plus any origins configured in ASSAY_ALLOWED_ORIGINS.
    """
    if not origin_header:
        return None

    origin_clean = origin_header.strip()
    allowed_configured = os.environ.get("ASSAY_ALLOWED_ORIGINS", "")
    if allowed_configured:
        allowed_list = [o.strip() for o in allowed_configured.split(",") if o.strip()]
        if origin_clean in allowed_list:
            return origin_clean

    parsed = urlparse(origin_clean)
    if parsed.hostname in ("127.0.0.1", "localhost"):
        return origin_clean

    return None
