"""Descarga con caché local de `tasa_desempleo` EPH desde `datos.gob.ar`."""

from __future__ import annotations

import json
from typing import List

import requests

from .config import CACHE_DIR, DATOS_GOB_API, DESEMPLEO_SERIES_ID, HTTP_HEADERS


def fetch_desempleo_raw(
    start_date: str = "2003-01-01",
    force_refresh: bool = False,
    timeout: int = 25,
) -> List[List]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cpath = CACHE_DIR / f"eph_{DESEMPLEO_SERIES_ID}_{start_date}.json"
    if cpath.exists() and not force_refresh:
        try:
            data = json.loads(cpath.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
        except Exception:
            pass

    resp = requests.get(
        DATOS_GOB_API,
        params={"ids": DESEMPLEO_SERIES_ID, "start_date": start_date, "limit": 500},
        headers=HTTP_HEADERS,
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json().get("data", [])
    if data:
        cpath.write_text(json.dumps(data), encoding="utf-8")
    return data
