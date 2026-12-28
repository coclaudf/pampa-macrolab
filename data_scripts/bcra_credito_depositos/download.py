"""Descarga con caché local desde API BCRA v4.0 para crédito privado y depósitos en USD."""

from __future__ import annotations

import json
import time
import warnings
from pathlib import Path
from typing import Dict, List, Optional

import requests

from .config import API_BCRA_BASE, CACHE_DIR, HTTP_HEADERS

warnings.filterwarnings("ignore", message="Unverified HTTPS request")


def _cache_file(var_id: int, desde: str, hasta: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"bcra_v4_{var_id}_{desde}_{hasta}.json"


def fetch_variable_daily(
    var_id: int,
    desde: str,
    hasta: str,
    use_cache: bool = True,
    force_refresh: bool = False,
    timeout: int = 25,
    max_retries: int = 3,
) -> List[Dict]:
    """Descarga todos los registros diarios de una variable de la API BCRA v4.0."""
    cpath = _cache_file(var_id, desde, hasta)
    if use_cache and not force_refresh and cpath.exists():
        try:
            cached = json.loads(cpath.read_text(encoding="utf-8"))
            if isinstance(cached, list) and cached:
                return cached
        except Exception:
            pass

    all_rows: List[Dict] = []
    offset = 0
    limit = 3000
    url = f"{API_BCRA_BASE}/{var_id}"

    while True:
        params = {"desde": desde, "hasta": hasta, "limit": limit, "offset": offset}
        last_err: Optional[Exception] = None
        payload = None
        for attempt in range(1, max_retries + 1):
            try:
                resp = requests.get(url, params=params, headers=HTTP_HEADERS, timeout=timeout, verify=False)
                resp.raise_for_status()
                payload = resp.json()
                break
            except Exception as exc:
                last_err = exc
                time.sleep(1.5 * attempt)
        if payload is None:
            raise RuntimeError(f"Error consultando BCRA v4.0 ID={var_id} ({desde}→{hasta}): {last_err}")

        results = payload.get("results", [])
        if not results:
            break
        batch = results[0].get("detalle", []) if isinstance(results[0], dict) else []
        if not batch:
            break
        all_rows.extend(batch)
        if len(batch) < limit:
            break
        offset += limit

    if use_cache and all_rows:
        cpath.write_text(json.dumps(all_rows, ensure_ascii=False), encoding="utf-8")
    return all_rows
