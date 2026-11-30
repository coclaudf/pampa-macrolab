import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pypandoc
import streamlit as st
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


# ==============================================================================
# 1. LIMPIEZA Y DIAGNÓSTICO DE MARKDOWN
# ==============================================================================
def limpiar_markdown(texto: str, corregir_math: bool = True, corregir_bloques: bool = True) -> str:
    """Corrige los errores más frecuentes que rompen tablas y fórmulas en Pandoc."""
    resultado = texto.replace("\r\n", "\n")

    if corregir_math:
        # 1. Convertir delimitadores LaTeX estándar \[...\] y \(...\) a $$...$$ y $...$
        resultado = re.sub(
            r"\\\[(.*?)\\\]",
            lambda m: f"\n$$\n{m.group(1).strip()}\n$$\n",
            resultado,
            flags=re.DOTALL,
        )
        resultado = re.sub(
            r"\\\((.*?)\\\)",
            lambda m: f"${m.group(1).strip()}$",
            resultado,
            flags=re.DOTALL,
        )

        # 2. Quitar espacios internos en fórmulas en línea ($ x + y $ -> $x + y$)
        # Evita tocar montos monetarios como "$ 1.500 millones"
        def _limpiar_inline(match: re.Match) -> str:
            contenido = match.group(1)
            contenido_strip = contenido.strip()
            if not contenido_strip:
                return match.group(0)
            if re.match(r"^\d[\d.,]*\s+[a-zA-ZáéíóúÁÉÍÓÚñÑ]", contenido_strip):
                return match.group(0)
            return f"${contenido_strip}$"

        resultado = re.sub(
            r"(?<!\$)\$(?!\$)([^\n$]+?)(?<!\$)\$(?!\$)",
            _limpiar_inline,
            resultado,
        )

    if corregir_bloques:
        # 3. Asegurar líneas en blanco antes y después de bloques $$ ... $$
        resultado = re.sub(r"([^\n])\n(\$\$)", r"\1\n\n\2", resultado)
        resultado = re.sub(r"(\$\$)\n([^\n])", r"\1\n\n\2", resultado)

        # 4. Asegurar línea en blanco antes de comenzar una tabla Markdown
        lineas = resultado.split("\n")
        lineas_limpias = []
        for i, linea in enumerate(lineas):
            es_fila_tabla = linea.strip().startswith("|") and "|" in linea.strip()[1:]
            if es_fila_tabla and i > 0:
                anterior = lineas[i - 1].strip()
                anterior_es_tabla = anterior.startswith("|") and "|" in anterior[1:]
                if anterior != "" and not anterior_es_tabla:
                    lineas_limpias.append("")
            lineas_limpias.append(linea)
        resultado = "\n".join(lineas_limpias)

    return resultado


def analizar_markdown(texto: str) -> dict:
    """Cuenta elementos clave para dar feedback rápido al usuario."""
    bloques_math = len(re.findall(r"\$\$.*?\$\$", texto, flags=re.DOTALL))
    texto_sin_bloques = re.sub(r"\$\$.*?\$\$", "", texto, flags=re.DOTALL)
    inline_math = len(re.findall(r"(?<!\$)\$(?!\$)[^\n$]+?(?<!\$)\$(?!\$)", texto_sin_bloques))
    encabezados = len(re.findall(r"^#{1,6}\s+", texto, flags=re.MULTILINE))

    tablas = 0
    en_tabla = False
    for linea in texto.splitlines():
        s = linea.strip()
        if s.startswith("|") and s.endswith("|") and len(s) > 2:
            if not en_tabla:
                tablas += 1
                en_tabla = True
        else:
            en_tabla = False

    return {
        "tablas": tablas,
        "bloques_math": bloques_math,
        "inline_math": inline_math,
        "encabezados": encabezados,
    }


# ==============================================================================
# 2. POST-PROCESAMIENTO VISUAL DE WORD (.DOCX)
# ==============================================================================
def _set_cell_background(cell, hex_color: str):
    tcPr = cell._tc.get_or_add_tcPr()
    for prev in tcPr.findall(qn("w:shd")):
        tcPr.remove(prev)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color.lstrip("#"))
    tcPr.append(shd)


def _set_cell_margins(cell, top=100, bottom=100, left=140, right=140):
    """Márgenes internos de celda en dxa (140 dxa ≈ 2.5 mm)."""
    tcPr = cell._tc.get_or_add_tcPr()
    for prev in tcPr.findall(qn("w:tcMar")):
        tcPr.remove(prev)
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, border_color="CBD5E1", header_border_color="1E3A5F"):
    tblPr = table._tbl.tblPr
    for prev in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(prev)
    borders = OxmlElement("w:tblBorders")
    config = {
        "top": ("single", "6", header_border_color),
        "bottom": ("single", "8", header_border_color),
        "left": ("none", "0", "auto"),
        "right": ("none", "0", "auto"),
        "insideH": ("single", "4", border_color),
        "insideV": ("single", "4", border_color),
    }
    for edge, (val, sz, color) in config.items():
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), sz)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tblPr.append(borders)


def _repeat_header_row(row):
    trPr = row._tr.get_or_add_trPr()
    if not trPr.findall(qn("w:tblHeader")):
        trPr.append(OxmlElement("w:tblHeader"))


def _prevent_row_split(row):
    trPr = row._tr.get_or_add_trPr()
    if not trPr.findall(qn("w:cantSplit")):
        trPr.append(OxmlElement("w:cantSplit"))


def estilizar_docx(ruta_docx: str, cfg: dict):
    """Mejora bordes, encabezados, tipografía y márgenes sin alterar ecuaciones OMML."""
    doc = Document(ruta_docx)

    # Configurar orientación y márgenes de página (fallback a A4 si Pandoc deja None)
    for section in doc.sections:
        ancho = section.page_width or Cm(21.0)
        alto = section.page_height or Cm(29.7)

        if cfg["orientacion"] == "Horizontal (ideal tablas anchas)":
            section.orientation = WD_ORIENT.LANDSCAPE
            section.page_width = max(ancho, alto)
            section.page_height = min(ancho, alto)
        else:
            section.orientation = WD_ORIENT.PORTRAIT
            section.page_width = min(ancho, alto)
            section.page_height = max(ancho, alto)

        margen = Cm(cfg["margen_cm"])
        section.top_margin = margen
        section.bottom_margin = margen
        section.left_margin = margen
        section.right_margin = margen

    # Tipografía base del estilo Normal
    try:
        normal_style = doc.styles["Normal"]
        normal_style.font.name = cfg["fuente"]
        normal_style.font.size = Pt(cfg["tamano_fuente"])
    except KeyError:
        pass

    # Estilizar encabezados
    color_acento_rgb = RGBColor.from_string(cfg["color_acento"].lstrip("#"))
    for nivel in range(1, 5):
        try:
            h_style = doc.styles[f"Heading {nivel}"]
            h_style.font.name = cfg["fuente"]
            h_style.font.color.rgb = color_acento_rgb
        except KeyError:
            pass

    # Estilizar tablas (preserva fórmulas nativas <m:oMath> intactas)
    if cfg["estilizar_tablas"]:
        for table in doc.tables:
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = True
            _set_table_borders(
                table,
                border_color="CBD5E1",
                header_border_color=cfg["color_acento"].lstrip("#"),
            )

            for r_idx, row in enumerate(table.rows):
                _prevent_row_split(row)
                if r_idx == 0 and cfg["repetir_encabezado"]:
                    _repeat_header_row(row)

                for cell in row.cells:
                    _set_cell_margins(cell)
                    if r_idx == 0:
                        _set_cell_background(cell, cfg["color_acento"])
                    elif cfg["filas_cebra"] and r_idx % 2 == 0:
                        _set_cell_background(cell, "F8FAFC")

                    for p in cell.paragraphs:
                        p.paragraph_format.space_before = Pt(2)
                        p.paragraph_format.space_after = Pt(2)
                        for run in p.runs:
                            run.font.name = cfg["fuente"]
                            run.font.size = Pt(max(cfg["tamano_fuente"] - 1, 8))
                            if r_idx == 0:
                                run.bold = True
                                run.font.color.rgb = RGBColor(255, 255, 255)

    doc.save(ruta_docx)


# ==============================================================================
# 3. SELECTOR DE CARPETA NATIVO (SOLO EN EJECUCIÓN LOCAL)
# ==============================================================================
def seleccionar_carpeta_nativa() -> str | None:
    """Abre el cuadro de diálogo de carpetas del SO en un subproceso aislado."""
    codigo = (
        "import tkinter as tk, tkinter.filedialog as fd; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
        "print(fd.askdirectory())"
    )
    try:
        salida = subprocess.check_output([sys.executable, "-c", codigo], text=True).strip()
        return salida if salida else None
    except Exception:
        return None


# ==============================================================================
# 4. INTERFAZ STREAMLIT
# ==============================================================================
st.set_page_config(
    page_title="Markdown a Word (Tablas y Fórmulas)",
    page_icon="📄",
    layout="wide",
)

st.title("📄 Conversor de Markdown a Word (.docx)")
st.caption("Convierte archivos o textos Markdown a Word con ecuaciones editables y tablas formateadas.")

# --- BARRA LATERAL: CONFIGURACIÓN ---
with st.sidebar:
    st.header("⚙️ Formato del Word")

    fuente = st.selectbox(
        "Tipografía principal",
        ["Calibri", "Arial", "Segoe UI", "Georgia", "Times New Roman"],
        index=0,
    )
    tamano_fuente = st.slider("Tamaño de letra (pt)", min_value=9, max_value=14, value=11)
    orientacion = st.radio(
        "Orientación de página",
        ["Vertical", "Horizontal (ideal tablas anchas)"],
        index=0,
    )
    margen_cm = st.slider("Márgenes (cm)", min_value=1.2, max_value=3.5, value=2.2, step=0.1)

    st.divider()
    st.subheader("📊 Estilo de tablas")
    estilizar_tablas = st.checkbox("Aplicar bordes y diseño profesional", value=True)
    color_acento = st.color_picker("Color de encabezados", value="#1E3A5F")
    filas_cebra = st.checkbox("Alternar sombreado suave en filas", value=True)
    repetir_encabezado = st.checkbox("Repetir encabezado si la tabla salta de página", value=True)

    st.divider()
    st.subheader("🔧 Opciones avanzadas")
    corregir_math = st.checkbox("Corregir espacios en fórmulas ($ x $ → $x$)", value=True)
    corregir_bloques = st.checkbox("Asegurar líneas en blanco en tablas/ecuaciones", value=True)
    incluir_toc = st.checkbox("Incluir índice automático (Tabla de contenidos)", value=False)
    plantilla_usuario = st.file_uploader(
        "Plantilla Word base opcional (.docx)",
        type=["docx"],
        help="Si subís un .docx propio, Pandoc heredará sus estilos, encabezados y pies de página.",
    )

# --- ENTRADA DE CONTENIDO ---
tab_archivo, tab_texto = st.tabs(["📁 Subir archivo .md", "📋 Pegar texto Markdown"])

contenido_md = ""
nombre_base = "documento_convertido"

with tab_archivo:
    archivo_md = st.file_uploader(
        "Arrastrá o elegí tu archivo Markdown",
        type=["md", "markdown", "txt"],
    )
    if archivo_md is not None:
        contenido_md = archivo_md.read().decode("utf-8", errors="replace")
        nombre_base = Path(archivo_md.name).stem

with tab_texto:
    ejemplo = (
        "# Informe de Resultados\n\n"
        "La ecuación dinámica viene dada por:\n\n"
        "$$\n\\pi_t = \\beta E_t[\\pi_{t+1}] + \\kappa x_t\n$$\n\n"
        "donde $\\beta \\in (0,1)$ es el factor de descuento.\n\n"
        "| Escenario | Variación (%) | Resultado |\n"
        "|---|---|---|\n"
        "| Base | 2,4% | Estable |\n"
        "| Alternativo | 4,1% | Expansivo |\n"
    )
    texto_pegado = st.text_area(
        "Pegá aquí tu contenido Markdown (con fórmulas $...$ y tablas |...|)",
        height=240,
        placeholder=ejemplo,
    )
    nombre_manual = st.text_input("Nombre del archivo de salida (sin extensión)", value="informe")
    if texto_pegado.strip():
        contenido_md = texto_pegado
        nombre_base = nombre_manual.strip() or "informe"

# --- DIAGNÓSTICO Y VISTA PREVIA ---
if contenido_md.strip():
    md_procesado = limpiar_markdown(
        contenido_md,
        corregir_math=corregir_math,
        corregir_bloques=corregir_bloques,
    )
    stats = analizar_markdown(md_procesado)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tablas detectadas", stats["tablas"])
    c2.metric("Fórmulas en bloque ($$)", stats["bloques_math"])
    c3.metric("Fórmulas en línea ($)", stats["inline_math"])
    c4.metric("Secciones (#)", stats["encabezados"])

    with st.expander("👁️ Vista previa rápida del contenido antes de convertir", expanded=False):
        st.markdown(md_procesado)

    st.divider()

    # --- CONVERSIÓN ---
    if st.button("🚀 Convertir a Word (.docx)", type="primary", use_container_width=True):
        try:
            with st.spinner("Generando documento Word con ecuaciones nativas y tablas formateadas..."):
                with tempfile.TemporaryDirectory() as tmpdir:
                    ruta_md_tmp = os.path.join(tmpdir, "entrada.md")
                    ruta_docx_tmp = os.path.join(tmpdir, f"{nombre_base}.docx")

                    with open(ruta_md_tmp, "w", encoding="utf-8") as f:
                        f.write(md_procesado)

                    extra_args = ["--standalone"]
                    if incluir_toc:
                        extra_args.append("--toc")

                    if plantilla_usuario is not None:
                        ruta_plantilla_tmp = os.path.join(tmpdir, "plantilla.docx")
                        with open(ruta_plantilla_tmp, "wb") as fp:
                            fp.write(plantilla_usuario.getbuffer())
                        extra_args.append(f"--reference-doc={ruta_plantilla_tmp}")

                    formato_entrada = (
                        "markdown"
                        "+tex_math_dollars"
                        "+tex_math_single_backslash"
                        "+pipe_tables"
                        "+grid_tables"
                    )

                    pypandoc.convert_file(
                        ruta_md_tmp,
                        to="docx",
                        format=formato_entrada,
                        outputfile=ruta_docx_tmp,
                        extra_args=extra_args,
                    )

                    cfg_estilo = {
                        "fuente": fuente,
                        "tamano_fuente": tamano_fuente,
                        "orientacion": orientacion,
                        "margen_cm": margen_cm,
                        "estilizar_tablas": estilizar_tablas,
                        "color_acento": color_acento,
                        "filas_cebra": filas_cebra,
                        "repetir_encabezado": repetir_encabezado,
                    }
                    estilizar_docx(ruta_docx_tmp, cfg_estilo)

                    with open(ruta_docx_tmp, "rb") as f_out:
                        st.session_state["docx_bytes"] = f_out.read()
                        st.session_state["docx_nombre"] = f"{nombre_base}.docx"

            st.success("✅ ¡Documento Word generado correctamente!")

        except Exception as e:
            st.error(f"Ocurrió un error durante la conversión: {e}")

# --- DESCARGA Y GUARDADO LOCAL ---
if "docx_bytes" in st.session_state:
    col_descarga, col_local = st.columns([1, 1])

    with col_descarga:
        st.subheader("⬇️ Descarga estándar")
        st.download_button(
            label=f"Descargar {st.session_state['docx_nombre']}",
            data=st.session_state["docx_bytes"],
            file_name=st.session_state["docx_nombre"],
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
        )

    with col_local:
        st.subheader("📂 Guardar en carpeta local")
        if "carpeta_destino" not in st.session_state:
            st.session_state["carpeta_destino"] = str(Path.home() / "Downloads")

        c_path, c_btn = st.columns([3, 1])
        with c_btn:
            st.write("")
            st.write("")
            if st.button("Elegir...", help="Abrir explorador de carpetas"):
                elegida = seleccionar_carpeta_nativa()
                if elegida:
                    st.session_state["carpeta_destino"] = elegida

        with c_path:
            carpeta = st.text_input(
                "Ruta de destino",
                value=st.session_state["carpeta_destino"],
            )
            st.session_state["carpeta_destino"] = carpeta

        if st.button("💾 Guardar directamente en esta carpeta", use_container_width=True):
            try:
                destino = Path(st.session_state["carpeta_destino"]) / st.session_state["docx_nombre"]
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(st.session_state["docx_bytes"])
                st.success(f"Guardado en: `{destino}`")
            except Exception as err:
                st.error(f"No se pudo guardar en esa ruta: {err}")
else:
    st.info("Subí un archivo `.md` o pegá texto Markdown arriba para comenzar.")