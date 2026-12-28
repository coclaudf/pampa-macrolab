"""Parser para la hoja `T.2.2` (series desestacionalizadas, miles de personas) de `trabajoregistrado_YYMM_estadisticas.xlsx`."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import openpyxl
import pandas as pd


def _norm(val: object) -> str:
    s = unicodedata.normalize("NFKD", str(val or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


_MES_ES = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12,
    "jan": 1, "apr": 4, "aug": 8, "dec": 12,
}


def _parse_fecha_ym(val: object) -> Optional[str]:
    if isinstance(val, datetime):
        return val.strftime("%Y-%m")
    if isinstance(val, pd.Timestamp):
        return val.strftime("%Y-%m")
    s = _norm(val)
    if not s:
        return None
    m = re.match(r"(\d{4})-(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    # Quirk real de SIPA T.2.2 desde may-17: mezcla datetime con strings 'may-17', 'sep-17', 'ene-18', etc.
    m2 = re.search(r"\b([a-z]{3})[a-z]*[\s\-/\.]+(\d{2}|\d{4})\b", s)
    if m2:
        mon_k = m2.group(1)
        if mon_k in _MES_ES:
            yr = int(m2.group(2))
            if yr < 100:
                yr += 2000 if yr <= 69 else 1900
            return f"{yr:04d}-{_MES_ES[mon_k]:02d}"
    return None


def parse_sipa_t22(xlsx_path: Path, sheet_name: str = "T.2.2") -> pd.DataFrame:
    """Extrae `empleo_asalariado_privado` y `empleo_monotributo` (puro) desestacionalizados."""
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    if sheet_name not in wb.sheetnames:
        raise ValueError(f"Hoja `{sheet_name}` no encontrada en {xlsx_path.name}. Hojas: {wb.sheetnames}")

    ws = wb[sheet_name]
    header_row_idx: Optional[int] = None
    col_map: Dict[str, int] = {}
    records: List[dict] = []

    for r_idx, row in enumerate(ws.iter_rows(values_only=True)):
        if header_row_idx is None:
            norm_cells = [_norm(c) for c in row]
            if any("periodo" in c for c in norm_cells) and any("asalariado" in c and "privado" in c for c in norm_cells):
                header_row_idx = r_idx
                for c_idx, txt in enumerate(norm_cells):
                    if "periodo" in txt:
                        col_map["fecha"] = c_idx
                    elif "asalariado" in txt and "privado" in txt:
                        col_map["empleo_asalariado_privado"] = c_idx
                    elif "monotributo" in txt and "social" not in txt:
                        col_map["empleo_monotributo"] = c_idx
                continue
        else:
            if not row or len(row) <= max(col_map.values()):
                continue
            ym = _parse_fecha_ym(row[col_map["fecha"]])
            if not ym:
                # Cortar al llegar a notas al pie después de los datos
                if records:
                    break
                continue
            priv_val = pd.to_numeric(row[col_map["empleo_asalariado_privado"]], errors="coerce") if "empleo_asalariado_privado" in col_map else pd.NA
            mono_val = pd.to_numeric(row[col_map["empleo_monotributo"]], errors="coerce") if "empleo_monotributo" in col_map else pd.NA
            records.append(
                {
                    "fecha_ym": ym,
                    "empleo_asalariado_privado": float(priv_val) if pd.notna(priv_val) else pd.NA,
                    "empleo_monotributo": float(mono_val) if pd.notna(mono_val) else pd.NA,
                }
            )

    wb.close()
    if not records:
        raise ValueError(f"No se pudieron extraer filas válidas de `{sheet_name}` en {xlsx_path.name}.")

    df = pd.DataFrame(records).drop_duplicates(subset=["fecha_ym"], keep="last").sort_values("fecha_ym").reset_index(drop=True)
    return df
