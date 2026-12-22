"""Parser flexible de archivos Excel mensuales de Cuenta AIF (MECON, 2004–actualidad).

Contempla las variantes estructurales detectadas entre 2004 y 2026:
- Archivos `.xls` (`xlrd`) y `.xlsx` (`openpyxl(..., data_only=True)`).
- Hoja objetivo: prioriza una hoja llamada `AIF` o la primera hoja del libro.
- Columna objetivo: detecta dinámicamente la última columna (más a la derecha) cuyo
  encabezado normalizado dice `TOTAL` (col 10 en 2004, col 9 en 2015–2025, col 8 en 2026).
- Fila objetivo: cualquier fila cuya etiqueta en las primeras columnas arranque con `XIV)`
  (cambia de nombre entre "SUPERAVIT PRIMARIO SIN PRIVATIZAC." y "RESULTADO PRIMARIO (XI-XII)").
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
import xlrd


def _norm(val: Any) -> str:
    if val is None:
        return ""
    s = str(val)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\s+", " ", s.lower()).strip()
    return s


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(" ", "")
    if not s or s in ("-", "—", "s/d", "n/a"):
        return None
    # Manejar formatos "1.234,5" o "1,234.5"
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _load_grid(path: Path) -> Tuple[str, List[List[Any]]]:
    """Carga la hoja `AIF` (o la primera hoja) como matriz de valores Python."""
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        try:
            sheet_name = wb.sheetnames[0]
            for name in wb.sheetnames:
                if _norm(name) == "aif":
                    sheet_name = name
                    break
            ws = wb[sheet_name]
            grid = [list(row) for row in ws.iter_rows(values_only=True)]
        finally:
            wb.close()
        return sheet_name, grid

    # .xls binario (xlrd)
    wb = xlrd.open_workbook(str(path))
    sheet_name = wb.sheet_names()[0]
    for name in wb.sheet_names():
        if _norm(name) == "aif":
            sheet_name = name
            break
    sh = wb.sheet_by_name(sheet_name)
    grid = [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)]
    return sheet_name, grid


def _find_total_col(grid: List[List[Any]], max_header_rows: int = 18) -> Optional[int]:
    """Encuentra la última columna (más a la derecha) cuyo encabezado normalizado es TOTAL."""
    best_col: Optional[int] = None
    for r in range(min(max_header_rows, len(grid))):
        row = grid[r]
        for c, val in enumerate(row):
            txt = _norm(val)
            compact = txt.replace(" ", "")
            # "T O T A L" o "TOTAL" o "TOTAL GENERAL"
            if compact == "total" or txt.startswith("total general") or txt == "total spnf":
                if best_col is None or c >= best_col:
                    best_col = c
    return best_col


def _find_xiv_row(grid: List[List[Any]]) -> Tuple[Optional[int], str]:
    """Encuentra la fila que arranca con 'XIV)' en las primeras 3 columnas."""
    for r, row in enumerate(grid):
        for c in range(min(3, len(row))):
            raw = str(row[c] or "").strip()
            norm = _norm(raw)
            if re.match(r"^xiv\s*\)", norm):
                # Capturar el texto completo concatenando la siguiente celda si XIV) está solo
                label = raw
                if len(norm) <= 5 and c + 1 < len(row) and str(row[c + 1] or "").strip():
                    label = f"{raw} {str(row[c + 1]).strip()}"
                return r, label
    return None, ""


def parse_aif_resultado_primario(path: Path) -> Dict[str, Any]:
    """Extrae el Resultado Primario (fila XIV, última columna TOTAL) en millones de ARS."""
    sheet_name, grid = _load_grid(path)
    if not grid:
        raise ValueError(f"El archivo {path.name} está vacío.")

    total_col = _find_total_col(grid)
    if total_col is None:
        raise ValueError(f"[{path.name} / {sheet_name}] No se encontró encabezado TOTAL.")

    xiv_row, concepto = _find_xiv_row(grid)
    if xiv_row is None:
        raise ValueError(f"[{path.name} / {sheet_name}] No se encontró fila XIV).")

    row_vals = grid[xiv_row]
    if total_col >= len(row_vals):
        raise ValueError(
            f"[{path.name} / {sheet_name}] Fila XIV) no tiene columna {total_col}."
        )

    valor = _to_float(row_vals[total_col])
    if valor is None:
        raise ValueError(
            f"[{path.name} / {sheet_name}] Valor no numérico en XIV)/col {total_col}: {row_vals[total_col]!r}"
        )

    return {
        "Resultado_Primario_MM_ARS": round(float(valor), 2),
        "Concepto_Fila_XIV": concepto,
        "Hoja_Origen": sheet_name,
        "Columna_Total_Idx": int(total_col),
    }
