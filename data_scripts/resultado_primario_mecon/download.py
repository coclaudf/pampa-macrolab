"""Descarga y descubrimiento de enlaces mensuales de Cuenta AIF en mecon.gob.ar.

Maneja:
- Rango de años 2004..actualidad en `https://www.mecon.gob.ar/onp/ejecucion/{year}`.
- Detección del bloque "CUENTA AIF SEC. PÚBLICO NACIONAL - BASE CAJA - MENSUAL".
- Fallback automático para el enlace roto histórico de septiembre 2007 (`sep07.xls` -> `set07.xls`).
- Caché local opcional en `cache/`, reintentos y headers de navegador.
"""

from __future__ import annotations

import re
import time
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests
import urllib3
from bs4 import BeautifulSoup

from .config import (
    CACHE_DIR,
    HTTP_HEADERS,
    MECON_YEAR_URL_TEMPLATE,
    MONTH_ABBR_ES,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _norm(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _detect_month_from_link(text: str, href: str) -> Optional[int]:
    """Identifica el número de mes (1..12) a partir del texto del enlace o nombre de archivo."""
    candidates = [_norm(text), _norm(Path(href).stem)]
    for cand in candidates:
        for mo, abbrs in MONTH_ABBR_ES.items():
            for ab in abbrs:
                if re.search(rf"(^|[^a-z]){re.escape(ab)}([^a-z]|$|\d)", cand):
                    return mo
                if cand.startswith(ab):
                    return mo
    return None


def _is_aif_section_heading(text: str) -> bool:
    t = _norm(text)
    return ("cuenta aif" in t or "ahorro inversion financiamiento" in t) and "mensual" in t and "acumulad" not in t


def _build_fallback_urls(url: str) -> List[str]:
    """Genera URLs alternativas si el enlace oficial devuelve 404 (ej. sep07.xls -> set07.xls)."""
    out = [url]
    fname = url.rsplit("/", 1)[-1]
    base = url.rsplit("/", 1)[0]
    low = fname.lower()
    if low != fname:
        out.append(f"{base}/{low}")
    if "sep" in low:
        out.append(f"{base}/{re.sub(r'sep', 'set', fname, flags=re.IGNORECASE)}")
        out.append(f"{base}/{re.sub(r'sep', 'set', low)}")
        out.append(f"{base}/{re.sub(r'sep', 'Set', low)}")
    elif "set" in low:
        out.append(f"{base}/{re.sub(r'set', 'sep', fname, flags=re.IGNORECASE)}")
        out.append(f"{base}/{re.sub(r'set', 'sep', low)}")
        out.append(f"{base}/{re.sub(r'set', 'Sep', low)}")
    # Probar variante de ruta si '../documentos/' quedó bajo '/ejecucion/'
    for u in list(out):
        if "/onp/ejecucion/documentos/" in u:
            out.append(u.replace("/onp/ejecucion/documentos/", "/onp/documentos/"))
    # Probar extensión alternativa .xls <-> .xlsx
    for u in list(out):
        if u.lower().endswith(".xls"):
            out.append(u + "x")
        elif u.lower().endswith(".xlsx"):
            out.append(u[:-1])
    # Deduplicar preservando orden
    seen = set()
    uniq = []
    for u in out:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    return uniq


def discover_year_aif_links(year: int, timeout: int = 25, retries: int = 3) -> Dict[int, str]:
    """Scrapes `mecon.gob.ar/onp/ejecucion/{year}` y devuelve `{mes: url_excel}` para Cuenta AIF mensual."""
    page_url = MECON_YEAR_URL_TEMPLATE.format(year=year)
    html = None
    final_page_url = page_url
    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(
                page_url, headers=HTTP_HEADERS, verify=False, timeout=timeout
            )
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"
            html = resp.text
            final_page_url = resp.url or page_url
            break
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * attempt)

    if html is None:
        raise RuntimeError(f"No se pudo acceder a {page_url}: {last_err}")

    soup = BeautifulSoup(html, "html.parser")
    # Respetar la URL real (sin forzar '/' al final): en navegadores,
    # '../documentos/...' desde '/onp/ejecucion/2026' resuelve a '/onp/documentos/...'
    base_url = final_page_url

    # 1. Intentar localizar primero la tabla/bloque específico de "CUENTA AIF ... MENSUAL"
    links: Dict[int, str] = {}
    for el in soup.find_all(["h1", "h2", "h3", "h4", "p", "td", "th", "strong", "b", "div", "caption"]):
        txt = el.get_text(" ", strip=True)
        if not txt or len(txt) > 180:
            continue
        if _is_aif_section_heading(txt) and "base caja" in _norm(txt):
            # Buscar en el contenedor inmediato o hermanos siguientes hasta encontrar enlaces Excel
            container = el.parent
            search_nodes = []
            if el.name in ("td", "th", "caption"):
                tbl = el.find_parent("table")
                if tbl:
                    search_nodes.append(tbl)
            else:
                sib = el.find_next_sibling()
                for _ in range(8):
                    if sib is None:
                        break
                    search_nodes.append(sib)
                    sib = sib.find_next_sibling()
                if container:
                    search_nodes.append(container)

            for node in search_nodes:
                anchors = node.find_all("a", href=True)
                found_here: Dict[int, str] = {}
                for a in anchors:
                    href = a["href"].strip()
                    if not urlparse(href).path.lower().endswith((".xls", ".xlsx")):
                        continue
                    mo = _detect_month_from_link(a.get_text(" ", strip=True), href)
                    if mo is not None and mo not in found_here:
                        # Evitar archivos acumulados o trimestrales
                        low = _norm(a.get_text(" ", strip=True) + " " + href)
                        if "acum" in low or "trim" in low or "anual" in low:
                            continue
                        found_here[mo] = urljoin(base_url, href)
                if len(found_here) >= 1:
                    links.update(found_here)
                    break
        if len(links) >= 1:
            break

    # 2. Fallback general: buscar enlaces Excel bajo cualquier heading con "AIF" o "BASE CAJA"
    if not links:
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not urlparse(href).path.lower().endswith((".xls", ".xlsx")):
                continue
            low = _norm(href + " " + a.get_text(" ", strip=True))
            if "acum" in low or "trim" in low or "anual" in low:
                continue
            # En páginas históricas, los archivos mensuales suelen llamarse ene04.xls, Sep26.xlsx, etc.
            yy = f"{year % 100:02d}"
            if re.search(rf"(ene|feb|mar|abr|may|jun|jul|ago|sep|set|oct|nov|dic).*{yy}", low):
                mo = _detect_month_from_link(a.get_text(" ", strip=True), href)
                if mo is not None and mo not in links:
                    links[mo] = urljoin(base_url, href)

    return dict(sorted(links.items()))


def download_excel_with_fallback(
    url: str,
    year: int,
    month: int,
    cache_dir: Path = CACHE_DIR,
    force: bool = False,
    timeout: int = 30,
) -> Tuple[Path, str]:
    """Descarga un Excel mensual de MECON probando fallbacks si es necesario.

    Devuelve `(ruta_local, url_real_descargada)`.
    """
    cache_dir.mkdir(parents=True, exist_ok=True)
    candidates = _build_fallback_urls(url)

    # Revisar caché primero
    if not force:
        for ext in (".xlsx", ".xls"):
            cached = cache_dir / f"aif_{year:04d}_{month:02d}{ext}"
            if cached.exists() and cached.stat().st_size > 2_000:
                return cached, url

    req_headers = dict(HTTP_HEADERS)
    req_headers["Referer"] = MECON_YEAR_URL_TEMPLATE.format(year=year)

    errors: List[str] = []
    for cand_url in candidates:
        ext = ".xlsx" if cand_url.lower().endswith(".xlsx") else ".xls"
        dest = cache_dir / f"aif_{year:04d}_{month:02d}{ext}"
        try:
            resp = requests.get(
                cand_url, headers=req_headers, verify=False, timeout=timeout
            )
            if resp.status_code != 200:
                errors.append(f"{cand_url.rsplit('/', 1)[-1]} -> HTTP {resp.status_code}")
                continue
            if len(resp.content) < 2_000:
                errors.append(f"{cand_url.rsplit('/', 1)[-1]} -> tamaño {len(resp.content)}B")
                continue
            dest.write_bytes(resp.content)
            return dest, cand_url
        except Exception as exc:
            errors.append(f"{cand_url.rsplit('/', 1)[-1]} -> {type(exc).__name__}: {exc}")

    detail = " | ".join(errors[:6])
    raise RuntimeError(f"No se pudo descargar {year:04d}-{month:02d} ({url}): {detail}")
