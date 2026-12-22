"""Cliente PostgREST para la API oficial del INDEC (`https://api.indec.gob.ar/v1/{slug}`).

Seguridad:
- La clave se recibe por parámetro o se lee de `INDEC_API_KEY` (entorno / `.env` local).
- Nunca se imprime ni se registra el valor de la clave en logs ni excepciones.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import requests
import urllib3

from .config import API_BASE_URL, CATALOG_BASE_URL, HTTP_HEADERS_BASE

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def resolve_api_key(explicit_key: Optional[str] = None) -> str:
    """Devuelve la clave API desde el argumento o `INDEC_API_KEY`."""
    if explicit_key and explicit_key.strip():
        return explicit_key.strip()
    return os.environ.get("INDEC_API_KEY", "").strip()


def build_auth_headers(api_key: str, header_mode: str = "apikey + Bearer (recomendado PostgREST)") -> Dict[str, str]:
    headers = dict(HTTP_HEADERS_BASE)
    if not api_key:
        return headers
    low = header_mode.lower()
    if "solo apikey" in low:
        headers["apikey"] = api_key
    elif "x-api-key" in low:
        headers["X-API-Key"] = api_key
    elif "solo authorization" in low:
        headers["Authorization"] = f"Bearer {api_key}"
    else:
        headers["apikey"] = api_key
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def fetch_catalog(timeout: int = 20) -> List[Dict[str, Any]]:
    """Lista los datasets públicos disponibles en `/api/datasets` (no requiere clave)."""
    items: List[Dict[str, Any]] = []
    page = 1
    while True:
        r = requests.get(
            f"{CATALOG_BASE_URL}?page={page}&limit=50",
            headers=HTTP_HEADERS_BASE,
            verify=False,
            timeout=timeout,
        )
        r.raise_for_status()
        payload = r.json().get("data", {})
        batch = payload.get("items", [])
        if not batch:
            break
        items.extend(batch)
        if page >= int(payload.get("totalPages", 1)):
            break
        page += 1
    return items


def fetch_dataset_rows(
    slug: str,
    api_key: Optional[str] = None,
    header_mode: str = "apikey + Bearer (recomendado PostgREST)",
    filters: Optional[Dict[str, str]] = None,
    page_size: int = 1000,
    max_rows: Optional[int] = None,
    timeout: int = 30,
    retries: int = 3,
) -> pd.DataFrame:
    """Consulta paginada a `https://api.indec.gob.ar/v1/{slug}`.

    Parameters
    ----------
    filters : dict[str, str] | None
        Filtros en sintaxis PostgREST, ej. `{"anio": "gte.2026", "region": "eq.Nacional"}`.
    """
    key = resolve_api_key(api_key)
    if not key:
        raise ValueError(
            "Falta `INDEC_API_KEY`. Cargala en la barra lateral de Streamlit o en tu archivo `.env` local."
        )

    headers = build_auth_headers(key, header_mode=header_mode)
    url = f"{API_BASE_URL}/{slug}"
    all_rows: List[dict] = []
    offset = 0

    while True:
        batch_limit = page_size
        if max_rows is not None:
            remaining = max_rows - len(all_rows)
            if remaining <= 0:
                break
            batch_limit = min(batch_limit, remaining)

        params: Dict[str, Any] = {"limit": batch_limit, "offset": offset}
        if filters:
            params.update(filters)

        data = None
        last_err: Optional[Exception] = None
        for attempt in range(1, retries + 1):
            try:
                resp = requests.get(
                    url, params=params, headers=headers, verify=False, timeout=timeout
                )
                if resp.status_code in (401, 403):
                    raise PermissionError(
                        f"HTTP {resp.status_code} en {slug}. Revisá la clave `INDEC_API_KEY` o probá otro modo de header."
                    )
                resp.raise_for_status()
                data = resp.json()
                break
            except PermissionError:
                raise
            except Exception as exc:
                last_err = exc
                if attempt < retries:
                    time.sleep(1.2 * attempt)

        if data is None:
            raise RuntimeError(f"Error consultando {url}: {last_err}")

        if not isinstance(data, list) or not data:
            break

        all_rows.extend(data)
        if len(data) < batch_limit:
            break
        offset += batch_limit

    if not all_rows:
        return pd.DataFrame()
    return pd.DataFrame(all_rows)


def test_connection(
    slug: str,
    api_key: Optional[str] = None,
    header_mode: str = "apikey + Bearer (recomendado PostgREST)",
) -> pd.DataFrame:
    """Trae hasta 5 filas de muestra para validar clave, header y nombres exactos de valores."""
    return fetch_dataset_rows(
        slug=slug,
        api_key=api_key,
        header_mode=header_mode,
        page_size=5,
        max_rows=5,
    )
