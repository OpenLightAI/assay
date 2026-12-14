"""Hybrid LLM Client for The Plan of Doom Multi-Agent Training Taskforce.

Supports:
  - Live frontier / local LLMs when configured:
      * Gemini (`gemini-3.8-flash` default via `google-genai` Interactions API or REST)
      * OpenRouter (`sk-or-v1-...` keys in `GEMINI_API_KEY` or `OPENROUTER_API_KEY` auto-routed to OpenRouter)
      * OpenAI (`gpt-4o-mini` / `OPENAI_API_KEY`)
      * Anthropic (`claude-3-5-sonnet-latest` / `ANTHROPIC_API_KEY`)
      * Local Ollama (`http://127.0.0.1:11434/api/chat`)
  - Automatic Singapore PII redaction (`redact_singapore_pii`) prior to any external API request
  - Seamless zero-cost offline fallback (`provider="offline"` or missing credentials)
"""

from __future__ import annotations

import json
import os
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from assay.security import validate_safe_target_url
from model.post_launch_monitor import redact_singapore_pii


ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_ANTHROPIC_MODEL = "claude-3-5-sonnet-latest"
DEFAULT_OLLAMA_MODEL = "llama3.2"

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", re.DOTALL | re.IGNORECASE)


def load_workspace_dotenv(dotenv_path: Optional[Path] = None) -> Dict[str, str]:
    """Loads key=value pairs from workspace `.env` into `os.environ` without overriding shell vars."""
    target = dotenv_path or (ROOT_DIR / ".env")
    loaded: Dict[str, str] = {}
    if not target.exists():
        return loaded
    try:
        for raw_line in target.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[len("export ") :].strip()
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                val = val[1:-1]
            if key and val and not val.startswith("your_"):
                os.environ.setdefault(key, val)
                loaded[key] = val
    except Exception:
        pass
    return loaded


def extract_json_payload(raw_text: str) -> Optional[Dict[str, Any]]:
    """Extracts a JSON object from raw LLM text or fenced markdown blocks."""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    match = _JSON_BLOCK_RE.search(cleaned)
    if match:
        try:
            parsed = json.loads(match.group(1))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return None
    return None


class TaskforceLLMClient:
    """Provider-agnostic LLM adapter with Singapore PII scrubbing and offline fallback."""

    def __init__(
        self,
        provider: str = "auto",
        model: Optional[str] = None,
        timeout_seconds: float = 20.0,
        ollama_base_url: str = "http://127.0.0.1:11434",
        load_dotenv: bool = True,
        dotenv_path: Optional[Path] = None,
    ) -> None:
        if load_dotenv:
            load_workspace_dotenv(dotenv_path=dotenv_path)
        self.requested_provider = provider.strip().lower()
        self.timeout_seconds = timeout_seconds
        self.ollama_base_url = ollama_base_url.rstrip("/")
        self.active_provider = self._resolve_provider(self.requested_provider)
        self.model = model or self._default_model_for(self.active_provider)
        self.calls_attempted = 0
        self.calls_succeeded = 0
        self.pii_redactions = 0
        self.last_error: Optional[str] = None
        self._lock = threading.Lock()
        self._consecutive_net_errors = 0
        self._discovered_openrouter_slugs: Optional[List[str]] = None

    @staticmethod
    def _is_openrouter_key(key: str) -> bool:
        return key.strip().startswith("sk-or-")

    @classmethod
    def _resolve_provider(cls, requested: str) -> str:
        if requested in ("offline", "none", "local_rules"):
            return "offline"

        gemini_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
        openrouter_key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()

        if requested == "openrouter":
            return "openrouter" if (openrouter_key or cls._is_openrouter_key(gemini_key)) else "offline"
        if requested == "gemini":
            if not gemini_key and openrouter_key:
                return "openrouter"
            if not gemini_key:
                return "offline"
            return "openrouter" if cls._is_openrouter_key(gemini_key) else "gemini"
        if requested in ("openai", "anthropic", "ollama"):
            if requested == "openai" and not os.environ.get("OPENAI_API_KEY"):
                return "offline"
            if requested == "anthropic" and not os.environ.get("ANTHROPIC_API_KEY"):
                return "offline"
            return requested

        # Auto-detection order: OpenRouter / Gemini -> OpenAI -> Anthropic -> offline
        if openrouter_key or cls._is_openrouter_key(gemini_key):
            return "openrouter"
        if gemini_key:
            return "gemini"
        if os.environ.get("OPENAI_API_KEY"):
            return "openai"
        if os.environ.get("ANTHROPIC_API_KEY"):
            return "anthropic"
        return "offline"

    @staticmethod
    def _default_model_for(provider: str) -> str:
        if provider == "openrouter":
            return os.environ.get("OPENROUTER_MODEL", f"google/{DEFAULT_GEMINI_MODEL}")
        if provider == "gemini":
            return DEFAULT_GEMINI_MODEL
        if provider == "openai":
            return DEFAULT_OPENAI_MODEL
        if provider == "anthropic":
            return DEFAULT_ANTHROPIC_MODEL
        if provider == "ollama":
            return DEFAULT_OLLAMA_MODEL
        return "offline-compositional-v3"

    @property
    def is_live(self) -> bool:
        limit = 10 if self.calls_succeeded > 0 else 2
        return self.active_provider != "offline" and self._consecutive_net_errors < limit

    @property
    def descriptor(self) -> str:
        return f"{self.active_provider}:{self.model}"

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
    ) -> Optional[Dict[str, Any]]:
        """Generates a structured JSON dictionary or returns None to trigger offline fallback."""
        if not self.is_live:
            return None

        # Scrub any Singapore NRIC / phone / account numbers before external network calls
        if self.active_provider in ("openrouter", "gemini", "openai", "anthropic"):
            safe_sys, stats_a = redact_singapore_pii(system_prompt)
            safe_usr, stats_b = redact_singapore_pii(user_prompt)
            redacted_count = sum(stats_a.values()) + sum(stats_b.values())
        else:
            safe_sys, safe_usr = system_prompt, user_prompt
            redacted_count = 0

        with self._lock:
            self.calls_attempted += 1
            self.pii_redactions += redacted_count

        try:
            raw_text = self._dispatch(safe_sys, safe_usr, temperature=temperature)
            parsed = extract_json_payload(raw_text or "")
            with self._lock:
                self._consecutive_net_errors = 0
                if parsed is not None:
                    self.calls_succeeded += 1
            return parsed
        except urllib.error.HTTPError as exc:
            with self._lock:
                self.last_error = f"HTTP {exc.code}: {exc.reason}"
                if exc.code in (401, 402, 403):
                    self._consecutive_net_errors += 100
            return None
        except Exception as exc:
            with self._lock:
                self.last_error = f"{type(exc).__name__}: {exc}"
                self._consecutive_net_errors += 1
            return None

    def _dispatch(self, system_prompt: str, user_prompt: str, temperature: float) -> str:
        if self.active_provider == "openrouter":
            return self._call_openrouter(system_prompt, user_prompt, temperature)
        if self.active_provider == "gemini":
            return self._call_gemini(system_prompt, user_prompt, temperature)
        if self.active_provider == "openai":
            return self._call_openai(system_prompt, user_prompt, temperature)
        if self.active_provider == "anthropic":
            return self._call_anthropic(system_prompt, user_prompt, temperature)
        if self.active_provider == "ollama":
            return self._call_ollama(system_prompt, user_prompt, temperature)
        return ""

    def _discover_openrouter_gemini_slugs(self, api_key: str) -> List[str]:
        with self._lock:
            if self._discovered_openrouter_slugs is not None:
                return list(self._discovered_openrouter_slugs)

        models_url = "https://openrouter.ai/api/v1/models"
        validate_safe_target_url(models_url, allow_localhost=False)
        found: List[str] = []
        try:
            req = urllib.request.Request(
                models_url,
                headers={"Authorization": f"Bearer {api_key}"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=min(self.timeout_seconds, 8.0)) as resp:
                data = json.loads(resp.read().decode("utf-8")).get("data", [])
            gemini_flash = [
                str(m.get("id", ""))
                for m in data
                if str(m.get("id", "")).startswith("google/gemini")
                and "flash" in str(m.get("id", "")).lower()
                and "image" not in str(m.get("id", "")).lower()
                and "lite" not in str(m.get("id", "")).lower()
                and ":free" not in str(m.get("id", "")).lower()
            ]
            gemini_flash.sort(reverse=True)
            found.extend(gemini_flash[:2])
        except Exception:
            pass
        found.append("openrouter/auto")
        with self._lock:
            self._discovered_openrouter_slugs = found
        return list(found)

    def _call_openrouter(self, system_prompt: str, user_prompt: str, temperature: float) -> str:
        api_key = (
            os.environ.get("OPENROUTER_API_KEY")
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or ""
        ).strip()
        if not api_key:
            return ""

        url = "https://openrouter.ai/api/v1/chat/completions"
        validate_safe_target_url(url, allow_localhost=False)

        with self._lock:
            current_model = self.model
        primary_slug = current_model if "/" in current_model else f"google/{current_model}"
        candidate_slugs = [primary_slug]

        last_err: Optional[Exception] = None
        idx = 0
        while idx < len(candidate_slugs):
            slug = candidate_slugs[idx]
            idx += 1
            payload = {
                "model": slug,
                "temperature": temperature,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                    "HTTP-Referer": "https://openlight.local",
                    "X-Title": "OpenLight Plan of Doom Taskforce",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                choices = body.get("choices", [])
                if choices:
                    with self._lock:
                        self.model = slug
                    return str(choices[0].get("message", {}).get("content", ""))
            except urllib.error.HTTPError as exc:
                last_err = exc
                if exc.code in (400, 404):
                    if len(candidate_slugs) == 1:
                        for fb in self._discover_openrouter_gemini_slugs(api_key):
                            if fb not in candidate_slugs:
                                candidate_slugs.append(fb)
                    continue
                raise
        if last_err is not None:
            raise last_err
        return ""

    def _call_gemini(self, system_prompt: str, user_prompt: str, temperature: float) -> str:
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
        if not api_key:
            return ""

        # Prefer official google-genai Interactions API when installed
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=api_key)
            if hasattr(client, "interactions"):
                interaction = client.interactions.create(
                    model=self.model,
                    system_instruction=system_prompt,
                    input=user_prompt,
                    generation_config={"temperature": temperature},
                )
                for output in getattr(interaction, "outputs", []):
                    if getattr(output, "type", "") == "text" and getattr(output, "text", ""):
                        return str(output.text)
            response = client.models.generate_content(
                model=self.model,
                contents=f"{system_prompt}\n\n{user_prompt}",
            )
            return str(getattr(response, "text", "") or "")
        except ImportError:
            pass

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        validate_safe_target_url(url, allow_localhost=False)
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        candidates = body.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            if parts:
                return str(parts[0].get("text", ""))
        return ""

    def _call_openai(self, system_prompt: str, user_prompt: str, temperature: float) -> str:
        api_key = os.environ.get("OPENAI_API_KEY", "")
        url = "https://api.openai.com/v1/chat/completions"
        validate_safe_target_url(url, allow_localhost=False)
        payload = {
            "model": self.model,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return str(body["choices"][0]["message"]["content"])

    def _call_anthropic(self, system_prompt: str, user_prompt: str, temperature: float) -> str:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        url = "https://api.anthropic.com/v1/messages"
        validate_safe_target_url(url, allow_localhost=False)
        payload = {
            "model": self.model,
            "max_tokens": 1024,
            "temperature": temperature,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body.get("content", [])
        return str(content[0].get("text", "")) if content else ""

    def _call_ollama(self, system_prompt: str, user_prompt: str, temperature: float) -> str:
        url = f"{self.ollama_base_url}/api/chat"
        validate_safe_target_url(url, allow_localhost=True)
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return str(body.get("message", {}).get("content", ""))
