"""Módulo para leer y estructurar archivos PDF de incidencias."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pymupdf


MESES_ES = {
    1: "enero",
    2: "febrero",
    3: "marzo",
    4: "abril",
    5: "mayo",
    6: "junio",
    7: "julio",
    8: "agosto",
    9: "septiembre",
    10: "octubre",
    11: "noviembre",
    12: "diciembre",
}


def validar_nombre_archivo(pdf_path: str | Path) -> Path:
    """Valida que el archivo exista, sea PDF y comience con 'incidencias'."""
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"El archivo debe tener extensión .pdf: {path.name}")
    if not path.name.lower().startswith("incidencias"):
        raise ValueError(
            f"El nombre del archivo debe comenzar con 'incidencias' (recibido: '{path.name}')."
        )
    return path


def parsear_tiempo_a_minutos(valor: Any) -> int | None:
    """Convierte una cadena 'H:MM' o 'HH:MM' a minutos totales."""
    if valor is None:
        return None
    s = str(valor).strip()
    m = re.match(r"^(\d+):(\d{1,2})(?::\d{1,2})?$", s)
    if not m:
        return None
    horas = int(m.group(1))
    minutos = int(m.group(2))
    return horas * 60 + minutos


def extraer_tabla_pdf(pdf_path: str | Path) -> pd.DataFrame:
    """Extrae todas las filas de incidencias de un PDF exportado desde tabla."""
    path = validar_nombre_archivo(pdf_path)
    doc = pymupdf.open(str(path))
    all_rows: list[dict[str, str]] = []

    try:
        for page in doc:
            page_dict = page.get_text("dict")
            spans: list[tuple[float, float, float, str]] = []
            for block in page_dict.get("blocks", []):
                if "lines" not in block:
                    continue
                for line in block["lines"]:
                    for span in line["spans"]:
                        txt = span.get("text", "").strip()
                        if txt:
                            x0, y0, x1, _y1 = span["bbox"]
                            spans.append((y0, x0, x1, txt))

            if not spans:
                continue

            # Agrupar spans por fila (coordenada Y dentro de 1.2 pt)
            spans.sort(key=lambda t: (t[0], t[1]))
            rows: list[tuple[float, list[tuple[float, float, str]]]] = []
            for y0, x0, x1, txt in spans:
                if rows and abs(rows[-1][0] - y0) < 1.2:
                    rows[-1][1].append((x0, x1, txt))
                else:
                    rows.append((y0, [(x0, x1, txt)]))

            if len(rows) < 2:
                continue

            # Detectar fila de encabezado
            header_idx = 0
            for idx, (_y, items) in enumerate(rows[:5]):
                joined = " ".join(t[2].lower() for t in items)
                if "distrito" in joined and ("localidad" in joined or "zona" in joined):
                    header_idx = idx
                    break

            header_items = sorted(rows[header_idx][1], key=lambda t: t[0])
            col_names = [t[2] for t in header_items]
            col_centers = [(t[0] + t[1]) / 2.0 for t in header_items]

            # Ubicar rango aproximado de columna EMPA para separar fusión EMPA + Zona
            empa_col_x0 = None
            zona_col_x1 = None
            for (hx0, hx1, hname) in header_items:
                low = hname.lower()
                if "empa" in low:
                    empa_col_x0 = hx0
                elif low == "zona":
                    zona_col_x1 = hx1

            for _y, items in rows[header_idx + 1 :]:
                row_dict = {c: "" for c in col_names}
                for x0, x1, txt in sorted(items, key=lambda t: t[0]):
                    # Separar caso donde EMPA y Zona se fusionan en un mismo span
                    m_merged = re.match(r"^(.+?)\s+(URBANO|RURAL)$", txt, re.IGNORECASE)
                    if (
                        m_merged
                        and empa_col_x0 is not None
                        and zona_col_x1 is not None
                        and (empa_col_x0 - 10) <= x0 <= (zona_col_x1 + 5)
                    ):
                        empa_col = next((c for c in col_names if "empa" in c.lower()), None)
                        zona_col = next((c for c in col_names if c.lower() == "zona"), None)
                        if empa_col and zona_col:
                            row_dict[empa_col] = m_merged.group(1).strip()
                            row_dict[zona_col] = m_merged.group(2).strip().upper()
                            continue

                    xc = (x0 + x1) / 2.0
                    best_idx = min(
                        range(len(col_centers)),
                        key=lambda i: abs(col_centers[i] - xc),
                    )
                    col = col_names[best_idx]
                    if row_dict[col]:
                        row_dict[col] = f"{row_dict[col]} {txt}".strip()
                    else:
                        row_dict[col] = txt

                # Ignorar filas vacías o repeticiones de encabezado
                if any(v.strip() for v in row_dict.values()):
                    all_rows.append(row_dict)
    finally:
        doc.close()

    if not all_rows:
        raise ValueError(f"No se pudieron extraer incidencias del archivo: {path.name}")

    df = pd.DataFrame(all_rows)
    return normalizar_dataframe(df)


def normalizar_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza nombres de columnas y tipos de datos para el análisis."""
    df = df.copy()

    # Mapeo flexible de columnas clave
    col_map: dict[str, str] = {}
    for col in df.columns:
        low = col.strip().lower()
        if low == "distrito":
            col_map[col] = "Distrito"
        elif low == "localidad":
            col_map[col] = "LOCALIDAD"
        elif "empa" in low:
            col_map[col] = "EMPA"
        elif low == "zona":
            col_map[col] = "Zona"
        elif low == "dia" or low == "día":
            col_map[col] = "Dia"
        elif low == "mes":
            col_map[col] = "Mes"
        elif "motivo" in low:
            col_map[col] = "MOTIVO_RECLAMO"
        elif "incidencia" in low:
            col_map[col] = "N_Incidencia"
        elif low in {"nis", "n.is", "nis cliente", "n° nis", "numero nis"} or "nis" in low:
            col_map[col] = "NIS"
        elif "medidor" in low or "contador" in low:
            col_map[col] = "Medidor"
        elif "nombre del cliente" in low or low in {"cliente", "titular", "nombre cliente"}:
            col_map[col] = "Nombre_cliente"
        elif "respuesta" in low:
            col_map[col] = "Tiempo_respuesta"
        elif "en término" in low or "en termino" in low:
            col_map[col] = "En_termino"
        elif "fuera de término" in low or "fuera de termino" in low:
            col_map[col] = "Fuera_de_termino"

    df = df.rename(columns=col_map)

    for req in ["Distrito", "LOCALIDAD", "EMPA", "Zona", "MOTIVO_RECLAMO", "N_Incidencia", "Tiempo_respuesta"]:
        if req not in df.columns:
            df[req] = ""

    # Limpieza básica
    df["Zona"] = df["Zona"].astype(str).str.strip().str.upper()
    df["EMPA"] = df["EMPA"].astype(str).str.strip()
    df["LOCALIDAD"] = df["LOCALIDAD"].astype(str).str.strip()
    df["MOTIVO_RECLAMO"] = df["MOTIVO_RECLAMO"].astype(str).str.strip()
    df["Distrito"] = df["Distrito"].astype(str).str.strip()
    df["N_Incidencia"] = df["N_Incidencia"].astype(str).str.strip()

    # Filtrar solo filas válidas con Zona URBANO o RURAL
    df = df[df["Zona"].isin(["URBANO", "RURAL"])].reset_index(drop=True)

    df["Fuera_de_termino"] = pd.to_numeric(df.get("Fuera_de_termino", 0), errors="coerce").fillna(0).astype(int)
    df["En_termino"] = pd.to_numeric(df.get("En_termino", 0), errors="coerce").fillna(0).astype(int)
    for req in ["NIS", "Medidor", "Nombre_cliente"]:
        if req not in df.columns:
            df[req] = ""
        df[req] = df[req].fillna("").astype(str).str.strip()

    # La fecha de la incidencia se reconstruye con Día/Mes y el año del número.
    df["Fecha_incidencia"] = ""
    df["Dia_semana"] = ""
    if "Dia" in df.columns and "Mes" in df.columns:
        from datetime import date
        anios = df["N_Incidencia"].astype(str).str.extract(r"^(20\d{2})-")[0]
        for idx in df.index:
            try:
                fecha = date(int(anios.loc[idx]), int(df.at[idx, "Mes"]), int(df.at[idx, "Dia"]))
                df.at[idx, "Fecha_incidencia"] = fecha.strftime("%d/%m/%Y")
                df.at[idx, "Dia_semana"] = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"][fecha.weekday()]
            except (ValueError, TypeError):
                pass

    # Observaciones suele contener marcas horarias de gestión; conservamos la primera marca legible,
    # sin asumir que representa el momento del reclamo.
    obs_cols = [c for c in df.columns if c.strip().lower() in {"observaciones", "operador_cod"}]
    df["Fecha_hora_registro"] = ""
    if obs_cols:
        texto_marcas = df[obs_cols].fillna("").astype(str).agg(" ".join, axis=1)
        marcas = texto_marcas.str.extract(r"(\d{2}/\d{2}/20\d{2}\s+\d{2}:\d{2}(?::\d{2})?)")[0]
        df["Fecha_hora_registro"] = marcas.fillna("").str.strip()

    df["Respuesta_min"] = df["Tiempo_respuesta"].apply(parsear_tiempo_a_minutos)

    return df


def detectar_metadatos(df: pd.DataFrame, pdf_path: str | Path) -> dict[str, str]:
    """Detecta automáticamente el distrito y el período (mes y año) a partir de los datos."""
    # Distrito
    distritos = [d for d in df["Distrito"].dropna().unique() if str(d).strip()]
    if distritos:
        raw_dist = str(distritos[0]).strip()
        # Capitalización amigable (ej. MARIA GRANDE -> María Grande)
        distrito = raw_dist.title()
        distrito = re.sub(r"\bMaria\b", "María", distrito)
    else:
        distrito = "Sin Especificar"

    # Mes
    mes_str = ""
    if "Mes" in df.columns:
        meses = pd.to_numeric(df["Mes"], errors="coerce").dropna().astype(int)
        if not meses.empty:
            mes_num = int(meses.mode().iloc[0])
            mes_str = MESES_ES.get(mes_num, str(mes_num))

    # Año (desde N_Incidencia ej. 2026-55458 o desde el nombre del archivo)
    anio_str = ""
    for val in df["N_Incidencia"].dropna().head(20):
        m = re.match(r"^(20\d{2})-", str(val).strip())
        if m:
            anio_str = m.group(1)
            break
    if not anio_str:
        m_file = re.search(r"(20\d{2})", os.path.basename(str(pdf_path)))
        if m_file:
            anio_str = m_file.group(1)

    if mes_str and anio_str:
        periodo = f"{mes_str} de {anio_str}"
    elif anio_str:
        periodo = anio_str
    elif mes_str:
        periodo = mes_str
    else:
        periodo = "Sin especificar"

    return {
        "distrito": distrito,
        "periodo": periodo,
        "anio": anio_str,
        "mes": mes_str,
    }
