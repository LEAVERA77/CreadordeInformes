"""Generación del informe de calidad en formato Microsoft Word (.docx)."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

from graficos import generar_grafico_empa


COLOR_TITULO = RGBColor(0x1B, 0x5E, 0x6F)      # Azul petróleo oscuro
COLOR_SUBTITULO = RGBColor(0x2E, 0x7D, 0x8A)   # Verde azulado medio
COLOR_TEXTO = RGBColor(0x1A, 0x1A, 0x1A)

HEX_HEADER = "E4ECF2"
HEX_ROW_ALT = "D9E2EC"
HEX_WHITE = "FFFFFF"
HEX_BORDER = "666666"


def _set_cell_shading(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=60, bottom=60, left=100, right=100) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, color: str = HEX_BORDER, sz: str = "4") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def _add_page_number_footer(section) -> None:
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run()
    run.font.name = "Calibri"
    run.font.size = Pt(9)
    run.font.color.rgb = COLOR_TEXTO

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)


def _add_section_heading(doc: Document, text: str, space_before: float = 12.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = COLOR_TITULO


def _add_zone_heading(doc: Document, text: str, space_before: float = 8.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = COLOR_SUBTITULO


def _add_body_text(doc: Document, text: str, size: float = 10.0, space_after: float = 5.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(size)
    r.font.color.rgb = COLOR_TEXTO


def _add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths_cm: list[float],
    bold_cols: set[int] | None = None,
) -> None:
    bold_cols = bold_cols or set()
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)

    # Encabezado
    hdr_cells = table.rows[0].cells
    # Repetir encabezado si la tabla salta de página
    trPr = table.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))

    for i, h_text in enumerate(headers):
        cell = hdr_cells[i]
        cell.width = Cm(col_widths_cm[i])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_shading(cell, HEX_HEADER)
        _set_cell_margins(cell, top=65, bottom=65, left=90, right=90)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h_text)
        r.font.name = "Calibri"
        r.font.size = Pt(9.5)
        r.font.bold = True
        r.font.color.rgb = COLOR_TEXTO

    # Filas de datos
    for r_idx, row_vals in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg = HEX_ROW_ALT if r_idx % 2 == 0 else HEX_WHITE
        for c_idx, val in enumerate(row_vals):
            cell = row_cells[c_idx]
            cell.width = Cm(col_widths_cm[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_shading(cell, bg)
            _set_cell_margins(cell, top=55, bottom=55, left=90, right=90)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(val))
            r.font.name = "Calibri"
            r.font.size = Pt(9.5)
            r.font.bold = c_idx in bold_cols
            r.font.color.rgb = COLOR_TEXTO


def generar_informe_docx(resultados: dict[str, Any], ruta_salida: str | Path) -> Path:
    """Crea el documento .docx replicando el formato y análisis del informe de referencia."""
    doc = Document()

    # Configurar página A4 y márgenes
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)
    _add_page_number_footer(section)

    # Estilo normal base
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10)
    normal_style.font.color.rgb = COLOR_TEXTO

    meta = resultados["metadatos"]
    distrito = meta.get("distrito", "Sin Especificar")
    periodo = meta.get("periodo", "Sin especificar")

    # --- PORTADA / PÁGINA 1 ---
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(4)
    r_title = p_title.add_run("INFORME DE CALIDAD DE SERVICIO")
    r_title.font.name = "Calibri"
    r_title.font.size = Pt(20)
    r_title.font.bold = True
    r_title.font.color.rgb = COLOR_TITULO

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(3)
    r_sub = p_sub.add_run(
        f"Distrito {distrito} · Comparativa por localidad, EMPA/guardia y motivo del reclamo"
    )
    r_sub.font.name = "Calibri"
    r_sub.font.size = Pt(11.5)
    r_sub.font.bold = True
    r_sub.font.color.rgb = COLOR_TEXTO

    p_per = doc.add_paragraph()
    p_per.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_per.paragraph_format.space_before = Pt(0)
    p_per.paragraph_format.space_after = Pt(10)
    r_per = p_per.add_run(f"Período: {periodo}")
    r_per.font.name = "Calibri"
    r_per.font.size = Pt(9.5)
    r_per.font.color.rgb = COLOR_TEXTO

    # Síntesis
    _add_section_heading(doc, "Síntesis", space_before=6.0)
    for parrafo in resultados["sintesis"]:
        _add_body_text(doc, parrafo, size=10.0, space_after=6.0)

    # Gráficos comparativos en Página 1
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        graf_urb = generar_grafico_empa(
            resultados["empa_urb"],
            "Incidencias urbanas · fuera de término por EMPA/guardia",
            tmp_path / "empa_urbano.png",
        )
        graf_rur = generar_grafico_empa(
            resultados["empa_rur"],
            "Incidencias rurales · fuera de término por EMPA/guardia",
            tmp_path / "empa_rural.png",
        )

        if graf_urb and graf_urb.exists():
            p_img1 = doc.add_paragraph()
            p_img1.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img1.paragraph_format.space_before = Pt(4)
            p_img1.paragraph_format.space_after = Pt(6)
            p_img1.add_run().add_picture(str(graf_urb), width=Inches(6.2))

        if graf_rur and graf_rur.exists():
            p_img2 = doc.add_paragraph()
            p_img2.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img2.paragraph_format.space_before = Pt(2)
            p_img2.paragraph_format.space_after = Pt(4)
            p_img2.add_run().add_picture(str(graf_rur), width=Inches(6.2))

    doc.add_page_break()

    # --- SECCIÓN 1: Indicadores generales del distrito ---
    _add_section_heading(doc, "1. Indicadores generales del distrito", space_before=0.0)
    _add_styled_table(
        doc,
        headers=["Zona", "Casos", "Fuera de término", "Tasa vencida", "A término", "Límite"],
        rows=[
            [
                g["zona"],
                str(g["casos"]),
                str(g["fuera"]),
                g["tasa_vencida_str"],
                g["a_termino_str"],
                g["limite"],
            ]
            for g in resultados["generales"]
        ],
        col_widths_cm=[2.8, 2.6, 3.0, 3.0, 3.0, 3.0],
        bold_cols={0, 3},
    )

    # --- SECCIÓN 2: Comparativa por EMPA a cargo de guardia ---
    _add_section_heading(doc, "2. Comparativa por EMPA a cargo de guardia", space_before=14.0)
    _add_body_text(
        doc,
        "Cada gráfico muestra la tasa de incidencias fuera de término dentro de cada EMPA; "
        "la etiqueta indica casos fuera / casos con estado. Colores: rojo >25%, ámbar >20% y verde ≤20%, "
        "solo como guía visual.",
        size=9.0,
        space_after=4.0,
    )

    _add_zone_heading(doc, "Zona Urbana")
    _add_styled_table(
        doc,
        headers=["EMPA / Guardia", "Casos", "Fuera de término", "% fuera", "Respuesta media*"],
        rows=[
            [r["empa"], str(r["casos"]), str(r["fuera"]), r["pct_str"], r["respuesta_media_str"]]
            for r in resultados["empa_urb"]
        ],
        col_widths_cm=[4.2, 3.2, 3.4, 3.2, 3.4],
        bold_cols={0, 3},
    )

    _add_zone_heading(doc, "Zona Rural")
    _add_styled_table(
        doc,
        headers=["EMPA / Guardia", "Casos", "Fuera de término", "% fuera", "Respuesta media*"],
        rows=[
            [r["empa"], str(r["casos"]), str(r["fuera"]), r["pct_str"], r["respuesta_media_str"]]
            for r in resultados["empa_rur"]
        ],
        col_widths_cm=[4.2, 3.2, 3.4, 3.2, 3.4],
        bold_cols={0, 3},
    )
    _add_body_text(
        doc,
        "* Promedio aritmético del tiempo de respuesta sobre las incidencias con registro válido.",
        size=8.5,
        space_after=4.0,
    )

    # --- SECCIÓN 3: Comparativa por localidad y EMPA ---
    _add_section_heading(doc, "3. Comparativa por localidad y EMPA", space_before=12.0)
    _add_body_text(
        doc,
        "En cada fila se informa el volumen y la tasa fuera de término de la localidad dentro del EMPA correspondiente:",
        size=9.5,
        space_after=4.0,
    )

    _add_zone_heading(doc, "Zona Urbana")
    _add_styled_table(
        doc,
        headers=["EMPA / guardia", "Localidad", "Casos", "Fuera de término", "% fuera"],
        rows=[
            [r["empa"], r["localidad"], str(r["casos"]), str(r["fuera"]), r["pct_str"]]
            for r in resultados["loc_urb"]
        ],
        col_widths_cm=[4.0, 4.0, 3.0, 3.2, 3.2],
        bold_cols={0},
    )

    _add_zone_heading(doc, "Zona Rural", space_before=10.0)
    _add_styled_table(
        doc,
        headers=["EMPA / Guardia", "Localidad", "Casos", "Fuera de término", "% fuera"],
        rows=[
            [r["empa"], r["localidad"], str(r["casos"]), str(r["fuera"]), r["pct_str"]]
            for r in resultados["loc_rur"]
        ],
        col_widths_cm=[4.0, 4.0, 3.0, 3.2, 3.2],
        bold_cols={0},
    )

    # --- SECCIÓN 4: Motivo del reclamo ---
    _add_section_heading(doc, "4. Motivo del reclamo", space_before=14.0)

    _add_zone_heading(doc, "Zona Urbana")
    _add_styled_table(
        doc,
        headers=["Motivo del reclamo", "Casos", "Fuera de término", "% fuera"],
        rows=[
            [r["motivo"], str(r["casos"]), str(r["fuera"]), r["pct_str"]]
            for r in resultados["motivos_urb"]
        ],
        col_widths_cm=[5.6, 3.8, 4.0, 4.0],
        bold_cols={0},
    )

    _add_zone_heading(doc, "Zona Rural", space_before=10.0)
    _add_styled_table(
        doc,
        headers=["Motivo del reclamo", "Casos", "Fuera de término", "% fuera"],
        rows=[
            [r["motivo"], str(r["casos"]), str(r["fuera"]), r["pct_str"]]
            for r in resultados["motivos_rur"]
        ],
        col_widths_cm=[5.6, 3.8, 4.0, 4.0],
        bold_cols={0},
    )

    # --- SECCIÓN 5: Reclamos puntuales con demora excesiva ---
    _add_section_heading(doc, "5. Reclamos puntuales con demora excesiva", space_before=14.0)
    _add_body_text(
        doc,
        f"A continuación, se identifican los casos marcados “Fuera de término” con mayores tiempos de respuesta "
        f"en el detalle de {distrito}. El exceso se calcula frente al límite por zona (1 h 30 min urbano; 3 h rural). "
        f"Se ordenan por exceso absoluto. Son casos prioritarios para reconstruir la secuencia "
        f"aviso–asignación–despacho–arribo–normalización, no evidencia aislada de responsabilidad causal. "
        f"La fecha se obtiene de Día/Mes y año del número de incidencia; la fecha/hora de reclamo se aproxima con la primera marca horaria disponible en el historial de operador/observaciones. "
        f"NIS, medidor y nombre del cliente se muestran cuando la fuente los aporta; de lo contrario se indica —.",
        size=9.5,
        space_after=4.0,
    )

    _add_zone_heading(doc, "Zona Urbana")
    _add_styled_table(
        doc,
        headers=["N.º incidencia", "Fecha", "Fecha/hora reclamo*", "Día", "NIS", "Medidor", "Cliente", "Localidad", "EMPA / guardia", "Motivo", "Respuesta", "Límite", "Exceso"],
        rows=[
            [
                r["incidencia"],
                r.get("fecha", "—"),
                r.get("hora_reclamo", "—"),
                r.get("dia", "—"),
                r.get("nis", "—"),
                r.get("medidor", "—"),
                r.get("cliente", "—"),
                r["localidad"],
                r["empa"],
                r["motivo"],
                r["respuesta"],
                r["limite"],
                r["exceso"],
            ]
            for r in resultados["demoras_urb"]
        ],
        col_widths_cm=[1.5, 1.3, 1.5, 1.0, 0.9, 1.0, 1.3, 1.4, 1.6, 1.6, 1.1, 1.0, 1.2],
        bold_cols={0, 12},
    )

    _add_zone_heading(doc, "Zona rural", space_before=10.0)
    _add_styled_table(
        doc,
        headers=["N.º incidencia", "Fecha", "Fecha/hora reclamo*", "Día", "NIS", "Medidor", "Cliente", "Localidad", "EMPA / guardia", "Motivo", "Respuesta", "Límite", "Exceso"],
        rows=[
            [
                r["incidencia"],
                r.get("fecha", "—"),
                r.get("hora_reclamo", "—"),
                r.get("dia", "—"),
                r.get("nis", "—"),
                r.get("medidor", "—"),
                r.get("cliente", "—"),
                r["localidad"],
                r["empa"],
                r["motivo"],
                r["respuesta"],
                r["limite"],
                r["exceso"],
            ]
            for r in resultados["demoras_rur"]
        ],
        col_widths_cm=[1.5, 1.3, 1.5, 1.0, 0.9, 1.0, 1.3, 1.4, 1.6, 1.6, 1.1, 1.0, 1.2],
        bold_cols={0, 12},
    )

    out_path = Path(ruta_salida)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path
