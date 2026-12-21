"""HTTP fetch with a cache fallback.

Project rule: if a site fails twice, use a fallback. `fetch_json` tries the live URL up to two times,
writes the response to the cache path on success, and otherwise returns the cached copy (if any).
"""
from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

USER_AGENT = "tariff-refund-triage/0.1 (portfolio project; research use)"


def fetch_json(url: str, cache_path: Path, params: dict | None = None, attempts: int = 2, timeout: int = 60,
               normalize=None):
    """Return (payload, status) where status is 'live' or 'cache'. Raises if both live and cache fail.
    normalize: optional function applied to a live payload before caching (for example a stable row order)."""
    last_err = None
    for i in range(attempts):
        try:
            r = requests.get(url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT},
                             allow_redirects=False)
            if r.status_code == 200 and r.text.strip():
                payload = r.json()
                if isinstance(payload, dict):
                    payload.pop("elapsedTime", None)  # volatile; keeps the committed cache stable
                if normalize:
                    payload = normalize(payload)
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(json.dumps(payload, indent=1))
                return payload, "live"
            last_err = f"HTTP {r.status_code} {r.headers.get('location', '')}".strip()
        except (requests.RequestException, ValueError) as e:  # network error or non-JSON body
            last_err = repr(e)
        time.sleep(1 + i)
    if cache_path.exists():
        return json.loads(cache_path.read_text()), "cache"
    raise RuntimeError(f"fetch failed and no cache for {url}: {last_err}")


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
