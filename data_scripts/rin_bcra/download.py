"""Descarga oficial de balances contables (.xls) y series de la API BCRA v4.0.

Incluye caché local opcional, reintentos y fallback automático si cambia el nombre
del archivo en la página de estados resumidos semanales del BCRA.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urljoin

import pandas as pd
import requests
import urllib3
from bs4 import BeautifulSoup

from .config import (
    API_BCRA_BASE,
    API_VARIABLES,
    CACHE_DIR,
    HTTP_HEADERS,
    URL_BALBCRHIS,
    URL_PAGE_BALANCES,
    URL_SERIE_ANUAL_ACTUAL,
    URL_SERIE_ANUAL_LEGACY,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _ensure_cache(cache_dir: Path = CACHE_DIR) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def _discover_serie_anual_url(timeout: int = 20) -> Optional[str]:
    """Busca el enlace actualizado a la serie anual de balances en bcra.gob.ar."""
    try:
        resp = requests.get(
            URL_PAGE_BALANCES, headers=HTTP_HEADERS, verify=False, timeout=timeout
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            low = href.lower()
            if (
                ("estados-resumidos" in low and "1998" in low and low.endswith((".xls", ".xlsx")))
                or ("serieanual" in low and low.endswith((".xls", ".xlsx")))
            ):
                return urljoin(URL_PAGE_BALANCES, href)
    except Exception:
        return None
    return None


def _emit(msg: str, progress_cb=None) -> None:
    print(f"[RIN] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def _is_cache_fresh(path: Path, max_age_hours: float) -> bool:
    if not path.exists() or path.stat().st_size <= 10_000:
        return False
    age_hours = (time.time() - path.stat().st_mtime) / 3600.0
    return age_hours < max_age_hours


def download_file(
    url: str,
    dest_path: Path,
    force: bool = False,
    max_age_hours: float = 12.0,
    timeout: int = 25,
    retries: int = 2,
    progress_cb=None,
) -> Path:
    """Descarga un archivo binario con caché por antigüedad y reintentos."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if not force and _is_cache_fresh(dest_path, max_age_hours):
        _emit(f"Usando caché local: {dest_path.name}", progress_cb)
        return dest_path

    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            _emit(f"Descargando {dest_path.name} (intento {attempt}/{retries})...", progress_cb)
            with requests.get(
                url,
                headers=HTTP_HEADERS,
                verify=False,
                timeout=timeout,
                stream=True,
            ) as resp:
                resp.raise_for_status()
                tmp = dest_path.with_suffix(dest_path.suffix + ".tmp")
                with open(tmp, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=65536):
                        if chunk:
                            f.write(chunk)
                tmp.replace(dest_path)
            _emit(f"Descargado OK: {dest_path.name} ({dest_path.stat().st_size // 1024} KB)", progress_cb)
            return dest_path
        except Exception as exc:
            last_err = exc
            _emit(f"Fallo intento {attempt}/{retries} en {dest_path.name}: {exc}", progress_cb)
            if attempt < retries:
                time.sleep(1.0)

    if dest_path.exists():
        _emit(f"Usando caché previo (red no disponible): {dest_path.name}", progress_cb)
        return dest_path
    raise RuntimeError(f"No se pudo descargar {url}: {last_err}")


def download_bcra_balances(
    cache_dir: Path = CACHE_DIR,
    force: bool = False,
    max_age_hours: float = 12.0,
    progress_cb=None,
) -> Dict[str, Path]:
    """Descarga ambos libros Excel contables oficiales del BCRA.

    Si la caché local está vigente (y `force=False`), evita el scraping de la página índice.
    """
    _ensure_cache(cache_dir)
    serie_path = cache_dir / "estados-resumidos-serie-anual.xls"
    bal_path = cache_dir / "balbcrhis.xls"

    if not force and _is_cache_fresh(serie_path, max_age_hours):
        _emit(f"Usando caché local: {serie_path.name}", progress_cb)
    else:
        last_err: Optional[Exception] = None
        downloaded_serie = False
        # 1. Probar primero la URL directa conocida (evita scrape lento innecesario)
        for url in [URL_SERIE_ANUAL_ACTUAL]:
            try:
                download_file(url, serie_path, force=True, max_age_hours=max_age_hours, progress_cb=progress_cb)
                downloaded_serie = True
                break
            except Exception as exc:
                last_err = exc

        # 2. Solo si falla la directa, descubrir el enlace actualizado en bcra.gob.ar
        if not downloaded_serie:
            _emit("Buscando enlace actualizado en bcra.gob.ar...", progress_cb)
            discovered = _discover_serie_anual_url(timeout=8)
            fallbacks = [u for u in [discovered, URL_SERIE_ANUAL_LEGACY] if u and u != URL_SERIE_ANUAL_ACTUAL]
            for url in fallbacks:
                try:
                    download_file(url, serie_path, force=True, max_age_hours=max_age_hours, progress_cb=progress_cb)
                    downloaded_serie = True
                    break
                except Exception as exc:
                    last_err = exc

        if not downloaded_serie and not serie_path.exists():
            raise RuntimeError(f"Error descargando Balance Semanal BCRA: {last_err}")

    download_file(URL_BALBCRHIS, bal_path, force=force, max_age_hours=max_age_hours, progress_cb=progress_cb)

    return {
        "serie_anual": serie_path,
        "balbcrhis": bal_path,
    }


def fetch_bcra_api_variable(
    id_variable: int,
    desde: str = "2004-01-01",
    hasta: Optional[str] = None,
    limit: int = 3000,
    timeout: int = 12,
    retries: int = 2,
    progress_cb=None,
) -> pd.DataFrame:
    """Consulta paginada a la API v4.0 de Estadísticas Monetarias del BCRA.

    Devuelve DataFrame con columnas ['fecha', 'valor'] ordenado ascendentemente.
    """
    if hasta is None:
        hasta = datetime.today().strftime("%Y-%m-%d")

    all_rows: List[dict] = []
    offset = 0
    while True:
        params = {
            "desde": desde,
            "hasta": hasta,
            "limit": limit,
            "offset": offset,
        }
        url = f"{API_BCRA_BASE}/{id_variable}"
        resp_data = None
        last_err: Optional[Exception] = None
        for attempt in range(1, retries + 1):
            try:
                _emit(f"Consultando API BCRA idVariable={id_variable} ({desde}→{hasta}, intento {attempt}/{retries})...", progress_cb)
                r = requests.get(
                    url, params=params, headers=HTTP_HEADERS, verify=False, timeout=timeout
                )
                r.raise_for_status()
                resp_data = r.json()
                break
            except Exception as exc:
                last_err = exc
                _emit(f"Fallo API idVariable={id_variable} intento {attempt}/{retries}: {exc}", progress_cb)
                if attempt < retries:
                    time.sleep(1.0)

        if resp_data is None:
            raise RuntimeError(
                f"Error consultando API BCRA idVariable={id_variable}: {last_err}"
            )

        results = resp_data.get("results", [])
        if not results:
            break
        detalle = results[0].get("detalle", [])
        if not detalle:
            break
        all_rows.extend(detalle)
        if len(detalle) < limit:
            break
        offset += limit

    if not all_rows:
        return pd.DataFrame(columns=["fecha", "valor"])

    df = pd.DataFrame(all_rows)
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")
    df = df.dropna(subset=["fecha"]).drop_duplicates(subset=["fecha"], keep="last")
    return df.sort_values("fecha").reset_index(drop=True)


def download_api_bundle(
    desde: str = "2004-01-01",
    hasta: Optional[str] = None,
    variables: Optional[Dict[int, str]] = None,
    cache_dir: Path = CACHE_DIR,
    save_cache: bool = True,
    progress_cb=None,
) -> Dict[int, pd.DataFrame]:
    """Descarga el conjunto de variables BCRA API v4.0 necesarias para el RIN."""
    _ensure_cache(cache_dir)
    if variables is None:
        variables = API_VARIABLES

    out: Dict[int, pd.DataFrame] = {}
    for var_id in variables:
        df = fetch_bcra_api_variable(var_id, desde=desde, hasta=hasta, progress_cb=progress_cb)
        out[var_id] = df
        if save_cache:
            tag = re.sub(r"[^0-9-]", "", f"{desde}_{hasta or 'hoy'}")
            cache_file = cache_dir / f"api_{var_id}_{tag}.json"
            serial = [
                {"fecha": d.strftime("%Y-%m-%d"), "valor": (None if pd.isna(v) else float(v))}
                for d, v in zip(df["fecha"], df["valor"])
            ]
            cache_file.write_text(json.dumps(serial, ensure_ascii=False), encoding="utf-8")
    return out
