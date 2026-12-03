#!/usr/bin/env python3
"""Interfaz web moderna (Flask) para el Creador de Informes de Calidad de Servicio."""

from __future__ import annotations

import base64
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request, send_file

from analizador import analizar_incidencias
from generador_docx import generar_informe_docx
from graficos import generar_grafico_empa
from parser_incidencias import detectar_metadatos, extraer_tabla_pdf

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

# Carpeta temporal para almacenar informes generados durante la sesión
STORAGE_DIR = Path(tempfile.gettempdir()) / "creador_informes_docx"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_FILES: dict[str, dict[str, Any]] = {}


def _img_a_data_uri(img_path: Path | None) -> str | None:
    if not img_path or not img_path.exists():
        return None
    data = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/procesar", methods=["POST"])
def api_procesar():
    if "archivo" not in request.files:
        return jsonify({"error": "No se recibió ningún archivo."}), 400

    archivo = request.files["archivo"]
    nombre = (archivo.filename or "").strip()
    if not nombre:
        return jsonify({"error": "Seleccioná un archivo PDF válido."}), 400

    if not nombre.lower().endswith(".pdf"):
        return jsonify({"error": "El archivo debe tener extensión .pdf."}), 400

    if not nombre.lower().startswith("incidencias"):
        return (
            jsonify(
                {
                    "error": (
                        f"El nombre del archivo debe comenzar con la palabra 'incidencias' "
                        f"(recibido: '{nombre}')."
                    )
                }
            ),
            400,
        )

    file_id = uuid.uuid4().hex
    work_dir = STORAGE_DIR / file_id
    work_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = work_dir / Path(nombre).name
    archivo.save(str(pdf_path))

    try:
        df = extraer_tabla_pdf(pdf_path)
        metadatos = detectar_metadatos(df, pdf_path)
        resultados = analizar_incidencias(df, metadatos)

        # Generar gráficos para vista previa web
        graf_urb = generar_grafico_empa(
            resultados["empa_urb"],
            "Incidencias urbanas · fuera de término por EMPA/guardia",
            work_dir / "empa_urbano.png",
        )
        graf_rur = generar_grafico_empa(
            resultados["empa_rur"],
            "Incidencias rurales · fuera de término por EMPA/guardia",
            work_dir / "empa_rural.png",
        )

        # Generar .docx descargable
        distrito_slug = (
            metadatos["distrito"]
            .replace(" ", "_")
            .replace("í", "i")
            .replace("á", "a")
            .replace("é", "e")
            .replace("ó", "o")
            .replace("ú", "u")
        )
        docx_name = f"Informe Calidad {distrito_slug} Detallado.docx"
        docx_path = work_dir / docx_name
        generar_informe_docx(resultados, docx_path)

        GENERATED_FILES[file_id] = {
            "path": docx_path,
            "name": docx_name,
        }

        return jsonify(
            {
                "ok": True,
                "file_id": file_id,
                "docx_name": docx_name,
                "download_url": f"/api/descargar/{file_id}",
                "total_incidencias": int(len(df)),
                "resultados": resultados,
                "graficos": {
                    "urbano": _img_a_data_uri(graf_urb),
                    "rural": _img_a_data_uri(graf_rur),
                },
            }
        )
    except Exception as exc:
        return jsonify({"error": f"Error al procesar el PDF: {exc}"}), 422


@app.route("/api/descargar/<file_id>", methods=["GET"])
def api_descargar(file_id: str):
    info = GENERATED_FILES.get(file_id)
    if not info or not Path(info["path"]).exists():
        return jsonify({"error": "El informe solicitado no está disponible."}), 404
    return send_file(
        str(info["path"]),
        as_attachment=True,
        download_name=info["name"],
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
