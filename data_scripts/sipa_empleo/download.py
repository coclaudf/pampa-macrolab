"""Descarga y caché del último Excel oficial SIPA (`trabajoregistrado_YYMM_estadisticas.xlsx`) y backfill `datos.gob.ar`."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

from .config import BACKFILL_IDS, CACHE_DIR, DATOS_GOB_API, HTTP_HEADERS, SIPA_PAGE_URL


def _sipa_sort_key(filename: str) -> Tuple[int, int]:
    m = re.search(r"trabajoregistrado_(\d{2})(\d{2})_estadisticas\.xlsx", filename, re.I)
    if not m:
        return (0, 0)
    return (int(m.group(1)), int(m.group(2)))


def discover_latest_sipa_xlsx_url(timeout: int = 20) -> Optional[str]:
    """Busca el enlace más reciente a `trabajoregistrado_YYMM_estadisticas.xlsx` en argentina.gob.ar."""
    resp = requests.get(SIPA_PAGE_URL, headers=HTTP_HEADERS, timeout=timeout)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    candidates: List[str] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        # Quirk real de argentina.gob.ar: algunos links vienen prefijados con "blank:#"
        href = re.sub(r"^blank:#", "", href, flags=re.I)
        if re.search(r"trabajoregistrado_\d{4}_estadisticas\.xlsx", href, re.I):
            if href.startswith("/"):
                href = f"https://www.argentina.gob.ar{href}"
            candidates.append(href)
    if not candidates:
        return None
    candidates = sorted(set(candidates), key=lambda u: _sipa_sort_key(u))
    return candidates[-1]


def download_sipa_xlsx(force_refresh: bool = False, timeout: int = 60) -> Tuple[Optional[Path], str]:
    """Descarga (o reutiliza caché) el último workbook oficial SIPA."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached_files = sorted(CACHE_DIR.glob("trabajoregistrado_*_estadisticas.xlsx"), key=lambda p: _sipa_sort_key(p.name))

    url: Optional[str] = None
    try:
        url = discover_latest_sipa_xlsx_url(timeout=20)
    except Exception as exc:
        if cached_files:
            return cached_files[-1], f"Usando caché local (no se pudo descubrir URL: {exc})"
        raise

    if not url:
        if cached_files:
            return cached_files[-1], "Usando caché local (sin enlace Excel detectado)."
        return None, "No se encontró enlace a trabajoregistrado_YYMM_estadisticas.xlsx"

    fname = Path(url.split("?")[0]).name
    dest = CACHE_DIR / fname
    if dest.exists() and not force_refresh and dest.stat().st_size > 100_000:
        return dest, f"Caché local: {fname}"

    print(f"[SIPA] Descargando {url} ...", flush=True)
    resp = requests.get(url, headers=HTTP_HEADERS, timeout=timeout)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest, f"Descargado: {fname} ({len(resp.content) / 1e6:.1f} MB)"


def fetch_datos_gob_backfill(force_refresh: bool = False, timeout: int = 25) -> Dict[str, List[List]]:
    """Descarga las series SIPA desde `datos.gob.ar` (backfill 2009–2011 y respaldo)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cpath = CACHE_DIR / "datos_gob_sipa_backfill.json"
    if cpath.exists() and not force_refresh:
        try:
            return json.loads(cpath.read_text(encoding="utf-8"))
        except Exception:
            pass

    out: Dict[str, List[List]] = {}
    for col, sid in BACKFILL_IDS.items():
        try:
            resp = requests.get(
                DATOS_GOB_API,
                params={"ids": sid, "start_date": "2009-01-01", "limit": 500},
                headers=HTTP_HEADERS,
                timeout=timeout,
            )
            resp.raise_for_status()
            out[col] = resp.json().get("data", [])
        except Exception as exc:
            print(f"[SIPA] Aviso backfill datos.gob.ar ({sid}): {exc}", flush=True)
            out[col] = []
    if any(out.values()):
        cpath.write_text(json.dumps(out), encoding="utf-8")
    return out
