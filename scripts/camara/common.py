"""Small HTTP boundary: bounded retry, no provider response bodies in exceptions."""

from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]


def load_env():
    path = ROOT / ".env.local"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def required(name):
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Missing configuration: {name}")
    return value


def request(url, *, method="GET", data=None, headers=None, raw=False, attempts=5):
    payload = json.dumps(data).encode() if data is not None else None
    req_headers = {"User-Agent": "camara-knowledge/0.1", **(headers or {})}
    if payload is not None:
        req_headers["Content-Type"] = "application/json"
    for attempt in range(attempts):
        try:
            with urlopen(
                Request(url, data=payload, headers=req_headers, method=method),
                timeout=90,
            ) as response:
                body = response.read()
                return body if raw else (json.loads(body) if body else None)
        except HTTPError as exc:
            retryable = exc.code in (429, 500, 502, 503, 504) or (
                exc.code == 403 and exc.headers.get("X-RateLimit-Remaining") == "0"
            )
            if not retryable or attempt == attempts - 1:
                raise RuntimeError(
                    f"{urlparse(url).hostname}: HTTP {exc.code}"
                ) from None
            wait = exc.headers.get("Retry-After", "")
            reset = exc.headers.get("X-RateLimit-Reset", "")
            delay = (
                float(wait)
                if wait.isdigit()
                else (
                    max(1, float(reset) - time.time())
                    if reset.isdigit()
                    else 2**attempt
                )
            )
            if delay > 120:
                raise RuntimeError(
                    "Provider rate limit requires waiting more than 120 seconds; rerun later."
                ) from None
            time.sleep(min(delay, 60))
        except (URLError, TimeoutError):
            if attempt == attempts - 1:
                raise RuntimeError(
                    f"{urlparse(url).hostname}: network unavailable"
                ) from None
            time.sleep(2**attempt)


def github_token():
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if token:
        return token
    try:
        result = subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True, timeout=10
        )
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


class Supabase:
    def __init__(self):
        self.base = required("NEXT_PUBLIC_SUPABASE_URL").rstrip("/")
        self.key = required("SUPABASE_SECRET_KEY")

    def call(self, path, method="GET", data=None, *, prefer=None):
        headers = self.auth_headers()
        if prefer:
            headers["Prefer"] = prefer
        return request(
            f"{self.base}/rest/v1/{path}", method=method, data=data, headers=headers
        )

    def upsert(self, table, rows, conflict="id"):
        if rows:
            return self.call(
                f"{table}?on_conflict={conflict}",
                "POST",
                rows,
                prefer="resolution=merge-duplicates",
            )

    def rpc(self, name, params):
        return self.call("rpc/" + name, "POST", params)

    def auth_headers(self):
        headers = {"apikey": self.key}
        if not self.key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {self.key}"
        return headers

    def auth(self, path, data=None, method="POST"):
        return request(
            f"{self.base}/auth/v1/{path}",
            method=method,
            data=data,
            headers=self.auth_headers(),
        )


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
