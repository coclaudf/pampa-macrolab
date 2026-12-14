"""
Exportadores profesionales para PAMPA Macro Auditor:
  - Excel (.xlsx) multi-hoja estilizado con Tablas 1, 2, 3, Series Preparadas y Notas
  - CSV individuales por tabla
  - ZIP con todos los gráficos en PNG de alta resolución
  - Reporte PDF (fpdf2) con resumen ejecutivo, Tablas 1-3 y gráficos PNG incrustados
"""
from __future__ import annotations

import io
import zipfile
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .config import TABLE1_COLUMNS, TABLE2_COLUMNS, TABLE3_COLUMNS
from .preprocessing import PreparedSeries


def _sanitize_latin1(text: str) -> str:
    repl = {
        "—": "-",
        "–": "-",
        "Δ": "d",
        "α": "alpha",
        "β": "beta",
        "γ": "gamma",
        "λ": "lambda",
        "≤": "<=",
        "≥": ">=",
        "²": "^2",
        "≈": "~",
        "→": "->",
        "⚠️": "[!]",
        "✅": "[OK]",
        "🔴": "[!]",
        "🟢": "[OK]",
    }
    out = str(text)
    for k, v in repl.items():
        out = out.replace(k, v)
    return out.encode("latin-1", errors="replace").decode("latin-1")


def export_excel_workbook(
    table1: Optional[pd.DataFrame] = None,
    table2: Optional[pd.DataFrame] = None,
    table3: Optional[pd.DataFrame] = None,
    prepared_map: Optional[Dict[str, PreparedSeries]] = None,
    meta_info: Optional[Dict[str, object]] = None,
) -> bytes:
    """Genera un archivo Excel (.xlsx) con las 3 tablas obligatorias y series preparadas."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        t1 = table1 if (table1 is not None and not table1.empty) else pd.DataFrame(columns=TABLE1_COLUMNS)
        t2 = table2 if (table2 is not None and not table2.empty) else pd.DataFrame(columns=TABLE2_COLUMNS)
        t3 = table3 if (table3 is not None and not table3.empty) else pd.DataFrame(columns=TABLE3_COLUMNS)

        t1.to_excel(writer, sheet_name="Tabla1_Estacionariedad", index=False)
        t2.to_excel(writer, sheet_name="Tabla2_Auditoria_Residuos", index=False)
        t3.to_excel(writer, sheet_name="Tabla3_Cointegracion", index=False)

        if prepared_map:
            frames = []
            for sname, prep in prepared_map.items():
                cols = {
                    f"{sname}_orig": prep.raw,
                    f"{sname}_transf": prep.transformed,
                    f"{sname}_diff": prep.differenced,
                }
                if prep.hp_trend is not None:
                    cols[f"{sname}_hp_trend"] = prep.hp_trend
                    cols[f"{sname}_hp_cycle"] = prep.hp_cycle
                if prep.hamilton_cycle is not None and len(prep.hamilton_cycle) > 0:
                    cols[f"{sname}_ham_trend"] = prep.hamilton_trend
                    cols[f"{sname}_ham_cycle"] = prep.hamilton_cycle
                frames.append(pd.DataFrame(cols))
            df_series = pd.concat(frames, axis=1)
            df_series.index.name = "fecha"
            df_series.reset_index().to_excel(writer, sheet_name="Series_Preparadas", index=False)

        notes_rows = [
            {"Campo": "Generado", "Valor": datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
            {"Campo": "Herramienta", "Valor": "PAMPA Macro Auditor (independiente del DSGE)"},
            {"Campo": "Fuente de datos", "Valor": str((meta_info or {}).get("source_name", "N/A"))},
            {"Campo": "Rango temporal", "Valor": f"{(meta_info or {}).get('start_date', 'N/A')} -> {(meta_info or {}).get('end_date', 'N/A')}"},
            {"Campo": "Nota Tabla 1", "Valor": "Veredicto sugerido combina ADF, KPSS y DF-GLS al 5%; ZA reporta fecha exacta de quiebre endógeno."},
            {"Campo": "Nota Tabla 2", "Valor": "GARCH(1,1) y variante asimétrica se disparan automáticamente cuando ARCH-LM p < 0.05."},
            {"Campo": "Nota Tabla 3", "Valor": "Alerta_R2_mayor_DW = True advierte posible regresión espuria (Granger-Newbold) si Engle-Granger p >= 0.05."},
        ]
        pd.DataFrame(notes_rows).to_excel(writer, sheet_name="Notas_Metodologicas", index=False)

        # Estilizar encabezados y anchos
        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=10)
        for ws in writer.book.worksheets:
            ws.freeze_panes = "A2"
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            for col_idx in range(1, ws.max_column + 1):
                col_letter = get_column_letter(col_idx)
                max_len = max(
                    len(str(ws.cell(row=r, column=col_idx).value or ""))
                    for r in range(1, min(ws.max_row + 1, 60))
                )
                ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 36)

    buf.seek(0)
    return buf.getvalue()


def export_png_zip(charts_png: Dict[str, bytes]) -> bytes:
    """Empaqueta todos los gráficos PNG generados en un archivo .zip descargable."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname, png_bytes in charts_png.items():
            clean_name = fname if fname.lower().endswith(".png") else f"{fname}.png"
            zf.writestr(clean_name, png_bytes)
    buf.seek(0)
    return buf.getvalue()


def _pdf_add_table(pdf: FPDF, title: str, df: pd.DataFrame) -> None:
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, _sanitize_latin1(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if df is None or df.empty:
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 6, "Sin resultados ejecutados en este bloque.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)
        return

    cols = list(df.columns)
    usable_w = pdf.w - 2 * pdf.l_margin
    col_w = usable_w / max(len(cols), 1)
    font_size = 6.2 if len(cols) >= 12 else (7.2 if len(cols) >= 7 else 8.5)

    # Header
    pdf.set_font("Helvetica", "B", font_size)
    pdf.set_fill_color(15, 23, 42)
    pdf.set_text_color(255, 255, 255)
    for c in cols:
        lbl = _sanitize_latin1(str(c))
        if len(lbl) > 15:
            lbl = lbl[:14] + "."
        pdf.cell(col_w, 6, lbl, border=1, fill=True, align="C")
    pdf.ln()

    # Rows
    pdf.set_font("Helvetica", "", font_size)
    pdf.set_text_color(30, 41, 59)
    for idx, (_, row) in enumerate(df.iterrows()):
        fill = idx % 2 == 1
        pdf.set_fill_color(241, 245, 249)
        for c in cols:
            val = row[c]
            txt = "-" if pd.isna(val) else _sanitize_latin1(str(val))
            if len(txt) > 17:
                txt = txt[:16] + "."
            pdf.cell(col_w, 5.5, txt, border=1, fill=fill, align="C")
        pdf.ln()
    pdf.ln(4)


def export_pdf_report(
    table1: Optional[pd.DataFrame] = None,
    table2: Optional[pd.DataFrame] = None,
    table3: Optional[pd.DataFrame] = None,
    charts_png: Optional[Dict[str, bytes]] = None,
    meta_info: Optional[Dict[str, object]] = None,
) -> bytes:
    """Genera un reporte PDF horizontal (A4 landscape) con tablas y gráficos PNG."""
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    # Encabezado
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, pdf.w, 24, style="F")
    pdf.set_xy(12, 6)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 7, "PAMPA Macro Auditor - Reporte Econometrico de Series", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(12)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(148, 163, 184)
    src = _sanitize_latin1(str((meta_info or {}).get("source_name", "Dataset macroeconomico")))
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    pdf.cell(0, 5, f"Fuente: {src}  |  Generado: {ts}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_y(30)

    _pdf_add_table(pdf, "Tabla 1 - Estacionariedad y Quiebres Estructurales", table1)
    _pdf_add_table(pdf, "Tabla 2 - Auditoria de Residuos y GARCH Condicional", table2)
    if table3 is not None and not table3.empty:
        _pdf_add_table(pdf, "Tabla 3 - Cointegracion (Engle-Granger) y Alerta Espuria", table3)

    if charts_png:
        for title, png_bytes in charts_png.items():
            pdf.add_page()
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(15, 23, 42)
            pdf.cell(0, 7, _sanitize_latin1(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            img_stream = io.BytesIO(png_bytes)
            pdf.image(img_stream, x=12, y=22, w=pdf.w - 24)

    out = pdf.output()
    return bytes(out) if isinstance(out, (bytes, bytearray)) else out.encode("latin-1")
