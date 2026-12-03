#!/usr/bin/env python3
"""Programa principal para generar Informes de Calidad (.docx) a partir de PDFs de incidencias.

Uso:
    python generar_informe.py "Incidencias 2026.pdf"
    python generar_informe.py "Incidencias 2026.pdf" -o "Informe Calidad Maria_Grande Detallado.docx"
    python generar_informe.py ./carpeta_pdfs --salida-dir ./informes
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from analizador import analizar_incidencias
from generador_docx import generar_informe_docx
from parser_incidencias import detectar_metadatos, extraer_tabla_pdf, validar_nombre_archivo


def procesar_archivo(pdf_path: Path, ruta_salida: Path | None = None, salida_dir: Path | None = None) -> Path:
    """Procesa un único archivo PDF cuyo nombre comience con 'incidencias' y genera el .docx."""
    pdf_validado = validar_nombre_archivo(pdf_path)
    df = extraer_tabla_pdf(pdf_validado)
    metadatos = detectar_metadatos(df, pdf_validado)
    resultados = analizar_incidencias(df, metadatos)

    if ruta_salida is None:
        distrito_slug = metadatos["distrito"].replace(" ", "_").replace("í", "i").replace("á", "a").replace("é", "e").replace("ó", "o").replace("ú", "u")
        nombre_docx = f"Informe Calidad {distrito_slug} Detallado.docx"
        base_dir = salida_dir if salida_dir is not None else pdf_validado.parent
        ruta_salida = base_dir / nombre_docx

    generado = generar_informe_docx(resultados, ruta_salida)
    print(f"[OK] Informe generado: {generado}")
    return generado


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Genera un Informe de Calidad de Servicio en formato .docx a partir de "
            "un archivo PDF (o carpeta de PDFs) cuyo nombre comience con 'incidencias'."
        )
    )
    parser.add_argument(
        "entrada",
        help="Ruta a un archivo PDF que comience con 'incidencias' o a una carpeta con archivos PDF.",
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="output",
        default=None,
        help="Ruta de salida para el archivo .docx (solo aplica cuando la entrada es un único archivo).",
    )
    parser.add_argument(
        "--salida-dir",
        dest="salida_dir",
        default=None,
        help="Carpeta donde guardar los informes generados.",
    )

    args = parser.parse_args(argv)
    entrada = Path(args.entrada)
    salida_dir = Path(args.salida_dir) if args.salida_dir else None

    if not entrada.exists():
        print(f"[ERROR] No existe la ruta: {entrada}", file=sys.stderr)
        return 1

    if entrada.is_file():
        try:
            ruta_salida = Path(args.output) if args.output else None
            procesar_archivo(entrada, ruta_salida=ruta_salida, salida_dir=salida_dir)
            return 0
        except Exception as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1

    if entrada.is_dir():
        pdfs = sorted(
            p for p in entrada.iterdir()
            if p.is_file() and p.suffix.lower() == ".pdf" and p.name.lower().startswith("incidencias")
        )
        if not pdfs:
            print(
                f"[AVISO] No se encontraron archivos PDF que comiencen con 'incidencias' en: {entrada}",
                file=sys.stderr,
            )
            return 1

        errores = 0
        for pdf in pdfs:
            try:
                procesar_archivo(pdf, salida_dir=salida_dir)
            except Exception as exc:
                print(f"[ERROR] Al procesar {pdf.name}: {exc}", file=sys.stderr)
                errores += 1
        return 1 if errores else 0

    print(f"[ERROR] Ruta no válida: {entrada}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
