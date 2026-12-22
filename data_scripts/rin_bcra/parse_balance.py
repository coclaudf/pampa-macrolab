"""Parser flexible de Balances Semanales BCRA y `balbcrhis.xls`.

Reconoce variaciones históricas del plan de cuentas (2004–2026), detecta
automáticamente la unidad monetaria de cada hoja (miles vs. millones de ARS),
selecciona el último corte semanal disponible de cada mes y extrae los
Depósitos del Gobierno Nacional en moneda extranjera desde `balbcrhis.xls`.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

import pandas as pd
import xlrd


def _norm(text: object) -> str:
    """Normaliza etiquetas: minúsculas, sin tildes, sin puntos suspensivos ni espacios extra."""
    if text is None:
        return ""
    s = str(text)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    s = re.sub(r"[.\u2026_*(),;:-]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _to_float(val: object) -> float:
    if val is None or val == "":
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(" ", "")
    if not s or s in ("-", "—", "s/d", "n/a"):
        return 0.0
    # Si tiene coma como decimal estilo AR
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _detect_unit_multiplier_to_millions(sheet: xlrd.sheet.Sheet) -> float:
    """Devuelve el factor para convertir el valor bruto de la hoja a millones de ARS.

    - 'en miles de $' -> 1 / 1000
    - 'en millones de $' -> 1.0
    """
    header_text = " ".join(
        _norm(sheet.cell_value(r, c))
        for r in range(min(8, sheet.nrows))
        for c in range(min(6, sheet.ncols))
    )
    if "millones de" in header_text:
        return 1.0
    # Default histórico oficial BCRA: miles de pesos
    return 1e-3


def _find_date_row(sheet: xlrd.sheet.Sheet, datemode: int) -> Tuple[Optional[int], Dict[int, datetime]]:
    """Encuentra la fila con fechas de corte semanal y mapea col -> datetime."""
    best_row = None
    best_dates: Dict[int, datetime] = {}

    for r in range(min(12, sheet.nrows)):
        found: Dict[int, datetime] = {}
        for c in range(1, sheet.ncols):
            v = sheet.cell_value(r, c)
            ctype = sheet.cell_type(r, c)
            dt: Optional[datetime] = None
            if ctype == xlrd.XL_CELL_DATE:
                try:
                    dt = xlrd.xldate_as_datetime(v, datemode)
                except Exception:
                    dt = None
            elif isinstance(v, float) and 35000 < v < 60000:
                try:
                    dt = xlrd.xldate_as_datetime(v, datemode)
                except Exception:
                    dt = None
            elif isinstance(v, str):
                m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", v.strip())
                if m:
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    if y < 100:
                        y += 2000
                    try:
                        dt = datetime(y, mo, d)
                    except ValueError:
                        dt = None
            if dt and 1998 <= dt.year <= 2035:
                found[c] = dt
        if len(found) > len(best_dates):
            best_dates = found
            best_row = r

    return best_row, best_dates


def _find_section_rows(sheet: xlrd.sheet.Sheet) -> Tuple[int, int, int]:
    """Devuelve (activo_start, pasivo_start, pasivo_end) evitando notas al pie."""
    activo_start = 0
    pasivo_start = sheet.nrows
    pasivo_end = sheet.nrows

    for r in range(sheet.nrows):
        lbl = _norm(sheet.cell_value(r, 0))
        compact = lbl.replace(" ", "")
        if compact == "activo" and r < 20:
            activo_start = r
        elif compact == "pasivo" and r > activo_start and pasivo_start == sheet.nrows:
            pasivo_start = r
        elif pasivo_start < r and lbl.startswith("total del pasivo"):
            pasivo_end = r + 1
            break

    return activo_start, pasivo_start, pasivo_end


def _find_row_index(
    sheet: xlrd.sheet.Sheet,
    start_row: int,
    end_row: int,
    patterns: List[str],
    exclude: Optional[List[str]] = None,
) -> Optional[int]:
    """Busca la primera fila dentro de [start_row, end_row) que coincida con algún regex."""
    exclude = exclude or []
    for pat in patterns:
        rx = re.compile(pat)
        for r in range(start_row, end_row):
            lbl = _norm(sheet.cell_value(r, 0))
            if not lbl:
                continue
            if any(ex in lbl for ex in exclude):
                continue
            if rx.search(lbl):
                return r
    return None


def _find_titulos_me_row(sheet: xlrd.sheet.Sheet, pasivo_start: int, pasivo_end: int) -> Optional[int]:
    """Encuentra la subcuenta '-en Moneda Extranjera' debajo de TITULOS EMITIDOS POR EL BCRA."""
    parent = _find_row_index(
        sheet,
        pasivo_start,
        pasivo_end,
        [r"titulos emitidos por el b ?c ?r ?a", r"titulos emitidos por el bcra"],
    )
    if parent is None:
        return None
    for r in range(parent + 1, min(parent + 8, pasivo_end)):
        lbl = _norm(sheet.cell_value(r, 0))
        if "en moneda extranjera" in lbl:
            return r
        # Si ya pasamos a otro rubro principal, cortar
        if "contrapartida" in lbl or "obligaciones" in lbl or "otros pasivos" in lbl:
            break
    return None


def _find_tc_row(sheet: xlrd.sheet.Sheet, start_row: int = 30) -> Optional[int]:
    """Ubica la fila de Tipo de Cambio de valuación del propio balance."""
    for r in range(start_row, sheet.nrows):
        lbl = _norm(sheet.cell_value(r, 0))
        if lbl.startswith("tipo de cambio"):
            return r
    return None


def parse_serie_anual_balances(
    xls_path: Path,
    year_from: int = 2004,
    year_to: int = 2026,
    target_months: Optional[Iterable[str]] = None,
    include_latest_partial: bool = False,
) -> Tuple[pd.DataFrame, List[str]]:
    """Extrae los saldos de fin de mes desde el Balance Semanal histórico.

    Parameters
    ----------
    xls_path : Path
        Ruta al archivo `estados-resumidos-serie-anual.xls` o `Serieanual.xls`.
    year_from, year_to : int
        Rango de años a parsear.
    target_months : iterable[str] | None
        Si se especifica (ej. ['2026-10', '2026-11']), parsea solo esos meses.
    include_latest_partial : bool
        Si True, permite incluir el último corte semanal aunque no sea cierre de mes
        (útil para monitoreo intrames; por defecto False para mantener serie homogénea).
    """
    wb = xlrd.open_workbook(str(xls_path))
    target_set: Optional[Set[str]] = set(target_months) if target_months else None
    records: List[dict] = []
    audit_notes: List[str] = []

    for name in wb.sheet_names():
        m = re.search(r"serie\s+semanal\s+(\d{4})", name, flags=re.IGNORECASE)
        if not m:
            continue
        year = int(m.group(1))
        if year < year_from or year > year_to:
            continue

        if target_set is not None:
            if not any(ym.startswith(f"{year}-") for ym in target_set):
                continue

        sh = wb.sheet_by_name(name)
        mult_to_millions = _detect_unit_multiplier_to_millions(sh)
        _, date_map = _find_date_row(sh, wb.datemode)
        if not date_map:
            audit_notes.append(f"[{name}] No se encontró fila de fechas.")
            continue

        # Agrupar columnas por YYYY-MM y elegir el último corte de cada mes
        by_ym: Dict[str, List[Tuple[datetime, int]]] = {}
        for col, dt in date_map.items():
            ym = dt.strftime("%Y-%m")
            if target_set is not None and ym not in target_set:
                continue
            by_ym.setdefault(ym, []).append((dt, col))

        activo_start, pasivo_start, pasivo_end = _find_section_rows(sh)

        # Mapeo flexible de filas contables
        r_res_brutas = _find_row_index(
            sh,
            activo_start,
            pasivo_start,
            [r"^oro,? divisas", r"^reservas internacionales$"],
        )
        # Si la fila 'RESERVAS INTERNACIONALES' es solo encabezado vacío, caer en oro/divisas
        if r_res_brutas is not None:
            sample_col = next(iter(date_map.keys()))
            if str(sh.cell_value(r_res_brutas, sample_col)).strip() == "":
                r_alt = _find_row_index(sh, activo_start, pasivo_start, [r"oro.*divisas"])
                if r_alt is not None:
                    r_res_brutas = r_alt

        r_encajes = _find_row_index(
            sh,
            pasivo_start,
            pasivo_end,
            [
                r"cuentas corrientes en otras monedas",
                r"entidades financieras.*moneda extranjera",
                r"depositos.*entidades financieras.*otras monedas",
            ],
        )
        r_medios_pago_me = _find_row_index(
            sh,
            pasivo_start,
            pasivo_end,
            [r"medios de pago en otras monedas"],
        )
        r_otros_dep_varios = _find_row_index(
            sh,
            pasivo_start,
            pasivo_end,
            [r"^otros depositos varios", r"^otros depositos$"],
            exclude=["gobierno"],
        )
        r_org_int = _find_row_index(
            sh,
            pasivo_start,
            pasivo_end,
            [r"obligaciones con organismos internacionales"],
        )
        r_conv_mult = _find_row_index(
            sh,
            pasivo_start,
            pasivo_end,
            [r"deudas por convenios multilaterales", r"convenios multilaterales de credito"],
        )
        r_otros_pasivos = _find_row_index(
            sh,
            pasivo_start,
            pasivo_end,
            [r"^otros pasivos$"],
        )
        r_titulos_me = _find_titulos_me_row(sh, pasivo_start, pasivo_end)
        r_tc = _find_tc_row(sh, start_row=max(20, pasivo_start - 10))

        # Log de auditoría por si falta algún rubro clave
        missing = [
            k
            for k, v in {
                "reservas_brutas": r_res_brutas,
                "encajes_me": r_encajes,
                "otros_pasivos": r_otros_pasivos,
            }.items()
            if v is None
        ]
        if missing:
            audit_notes.append(f"[{name}] Filas no encontradas: {', '.join(missing)}")

        for ym in sorted(by_ym.keys()):
            cuts = sorted(by_ym[ym], key=lambda x: x[0])
            dt_cut, col = cuts[-1]
            # Si no es el último día del mes y no pedimos parcial, omitir mes en curso
            # (salvo que sea un mes pasado donde BCRA haya publicado día 28/29/30)
            last_cal_day = pd.Timestamp(dt_cut).days_in_month
            if not include_latest_partial and dt_cut.day < last_cal_day - 4:
                continue

            def _get(row_idx: Optional[int]) -> float:
                if row_idx is None:
                    return 0.0
                return _to_float(sh.cell_value(row_idx, col)) * mult_to_millions

            tc_balance = _to_float(sh.cell_value(r_tc, col)) if r_tc is not None else 0.0

            rec = {
                "fecha_ym": ym,
                "fecha_corte_balance": dt_cut.strftime("%Y-%m-%d"),
                "TC_Balance": tc_balance,
                "Reservas_Brutas_ARS_M": _get(r_res_brutas),
                "Encajes_ME_ARS_M": _get(r_encajes),
                "Medios_Pago_ME_ARS_M": _get(r_medios_pago_me),
                "Otros_Dep_Varios_ARS_M": _get(r_otros_dep_varios),
                "Org_Int_ARS_M": _get(r_org_int),
                "Conv_Mult_ARS_M": _get(r_conv_mult),
                "Otros_Pasivos_ARS_M": _get(r_otros_pasivos),
                "Titulos_ME_ARS_M": _get(r_titulos_me),
                "unit_mult_to_millions": mult_to_millions,
            }
            records.append(rec)

    df = pd.DataFrame(records)
    if not df.empty:
        df = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    return df, audit_notes


def parse_balbcrhis_gov_me(
    xls_path: Path,
    year_from: int = 2004,
    year_to: int = 2026,
    target_months: Optional[Iterable[str]] = None,
) -> pd.DataFrame:
    """Extrae Depósitos del Gobierno Nacional en ME (en millones de ARS) desde `balbcrhis.xls`."""
    wb = xlrd.open_workbook(str(xls_path))
    sh_name = "B.C.R.A." if "B.C.R.A." in wb.sheet_names() else wb.sheet_names()[0]
    sh = wb.sheet_by_name(sh_name)
    target_set: Optional[Set[str]] = set(target_months) if target_months else None

    # Detectar dinámicamente la columna "Del Gobierno nacional / En moneda extranjera"
    # y la columna "Tipo de cambio de valuación"
    gov_me_col: Optional[int] = None
    tc_col: Optional[int] = None

    for c in range(sh.ncols):
        # Bloque en español (filas 17..25)
        txt = _norm(" ".join(str(sh.cell_value(r, c)) for r in range(17, min(26, sh.nrows))))
        txt_en = _norm(" ".join(str(sh.cell_value(r, c)) for r in range(5, min(12, sh.nrows))))
        if (
            ("moneda extranjera" in txt and "gobierno" in txt)
            or ("in foreign currency" in txt_en and "goverment" in txt_en)
            or ("in foreign currency" in txt_en and "government" in txt_en)
        ):
            # Excluir la columna de activos "Sector oficial / En moneda extranjera" (col ~20)
            if c >= 25:
                gov_me_col = c
        if "tipo de cambio" in txt or "exchange rate" in txt_en:
            tc_col = c

    # Fallbacks por posición documentada en balbcrhis.xls
    if gov_me_col is None and sh.ncols > 29:
        gov_me_col = 29
    if tc_col is None and sh.ncols > 42:
        tc_col = 42

    month_map = {
        "ene": 1, "jan": 1,
        "feb": 2,
        "mar": 3,
        "abr": 4, "apr": 4,
        "may": 5,
        "jun": 6,
        "jul": 7,
        "ago": 8, "aug": 8,
        "set": 9, "sep": 9,
        "oct": 10,
        "nov": 11,
        "dic": 12, "dec": 12,
    }

    rows: List[dict] = []
    for r in range(25, sh.nrows):
        yr_raw = sh.cell_value(r, 0)
        mo_raw = _norm(sh.cell_value(r, 1))
        if not yr_raw or not mo_raw:
            continue
        try:
            year = int(float(yr_raw))
        except Exception:
            continue
        if year < year_from or year > year_to:
            continue

        mo = None
        for k, v in month_map.items():
            if mo_raw.startswith(k):
                mo = v
                break
        if mo is None:
            continue

        ym = f"{year:04d}-{mo:02d}"
        if target_set is not None and ym not in target_set:
            continue

        val_raw = sh.cell_value(r, gov_me_col)
        if val_raw == "" or val_raw is None:
            continue
        # balbcrhis.xls expresa los montos en miles de ARS
        gov_me_ars_m = _to_float(val_raw) * 1e-3
        tc_bal = _to_float(sh.cell_value(r, tc_col)) if tc_col is not None else 0.0

        rows.append(
            {
                "fecha_ym": ym,
                "Dep_Gob_ME_ARS_M": gov_me_ars_m,
                "TC_Balbcrhis": tc_bal,
            }
        )

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    return df
