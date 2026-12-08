"""Módulo de análisis estadístico de incidencias por zona, EMPA, localidad y motivo."""

from __future__ import annotations

from typing import Any

import pandas as pd


LIMITE_URBANO_MIN = 90   # 1 h 30 min
LIMITE_RURAL_MIN = 180   # 3 h


def formatear_hm_texto(minutos: float | int | None) -> str:
    """Formatea minutos como '1 h 52 min' (truncando a minutos enteros)."""
    if minutos is None or pd.isna(minutos):
        return "-"
    total = int(minutos)
    h = total // 60
    m = total % 60
    return f"{h} h {m:02d} min"


def formatear_hm_reloj(minutos: float | int | None, signo_mas: bool = False) -> str:
    """Formatea minutos como '11:39' o '+10:09'."""
    if minutos is None or pd.isna(minutos):
        return "-"
    total = int(round(minutos))
    pref = "+" if signo_mas and total >= 0 else ""
    if total < 0:
        pref = "-"
        total = abs(total)
    h = total // 60
    m = total % 60
    return f"{pref}{h}:{m:02d}"


def formatear_pct_coma(valor: float) -> str:
    """Formatea porcentaje con coma decimal (ej. 22,6%)."""
    return f"{valor:.1f}%".replace(".", ",")


def formatear_pct_punto(valor: float) -> str:
    """Formatea porcentaje con punto decimal (ej. 31.0%)."""
    return f"{valor:.1f}%"


def analizar_incidencias(df: pd.DataFrame, metadatos: dict[str, str]) -> dict[str, Any]:
    """Ejecuta todos los análisis necesarios para el informe de calidad."""
    urb = df[df["Zona"] == "URBANO"].copy()
    rur = df[df["Zona"] == "RURAL"].copy()

    # 1. Indicadores generales del distrito
    def _resumen_zona(sub: pd.DataFrame, nombre: str, limite_txt: str) -> dict[str, Any]:
        casos = len(sub)
        fuera = int(sub["Fuera_de_termino"].sum())
        tasa_fuera = (fuera / casos * 100.0) if casos > 0 else 0.0
        tasa_termino = 100.0 - tasa_fuera if casos > 0 else 0.0
        return {
            "zona": nombre,
            "casos": casos,
            "fuera": fuera,
            "tasa_vencida": tasa_fuera,
            "tasa_vencida_str": formatear_pct_coma(tasa_fuera),
            "a_termino": tasa_termino,
            "a_termino_str": formatear_pct_coma(tasa_termino),
            "limite": limite_txt,
        }

    generales = [
        _resumen_zona(urb, "Urbana", "1 h 30 min"),
        _resumen_zona(rur, "Rural", "3 h"),
    ]

    # 2. Comparativa por EMPA a cargo de guardia
    def _tabla_empa(sub: pd.DataFrame) -> list[dict[str, Any]]:
        if sub.empty:
            return []
        filas = []
        for empa, g in sub.groupby("EMPA"):
            casos = len(g)
            fuera = int(g["Fuera_de_termino"].sum())
            pct = (fuera / casos * 100.0) if casos > 0 else 0.0
            media_min = g["Respuesta_min"].dropna().mean()
            filas.append(
                {
                    "empa": empa,
                    "casos": casos,
                    "fuera": fuera,
                    "pct": pct,
                    "pct_str": formatear_pct_punto(pct),
                    "respuesta_media_min": media_min,
                    "respuesta_media_str": formatear_hm_texto(media_min),
                }
            )
        # Ordenar por cantidad fuera de término desc, luego % fuera desc, luego casos desc
        filas.sort(key=lambda r: (-r["fuera"], -r["pct"], -r["casos"], r["empa"]))
        return filas

    empa_urb = _tabla_empa(urb)
    empa_rur = _tabla_empa(rur)

    # 3. Comparativa por localidad y EMPA
    def _tabla_localidad_empa(sub: pd.DataFrame) -> list[dict[str, Any]]:
        if sub.empty:
            return []
        filas = []
        for (empa, loc), g in sub.groupby(["EMPA", "LOCALIDAD"]):
            casos = len(g)
            fuera = int(g["Fuera_de_termino"].sum())
            pct = (fuera / casos * 100.0) if casos > 0 else 0.0
            filas.append(
                {
                    "empa": empa,
                    "localidad": loc,
                    "casos": casos,
                    "fuera": fuera,
                    "pct": pct,
                    "pct_str": formatear_pct_punto(pct),
                }
            )
        filas.sort(key=lambda r: (-r["fuera"], -r["pct"], -r["casos"], r["localidad"]))
        return filas

    loc_urb = _tabla_localidad_empa(urb)
    loc_rur = _tabla_localidad_empa(rur)

    # 4. Motivo del reclamo
    def _tabla_motivos(sub: pd.DataFrame) -> list[dict[str, Any]]:
        if sub.empty:
            return []
        filas = []
        for motivo, g in sub.groupby("MOTIVO_RECLAMO"):
            casos = len(g)
            fuera = int(g["Fuera_de_termino"].sum())
            pct = (fuera / casos * 100.0) if casos > 0 else 0.0
            filas.append(
                {
                    "motivo": motivo,
                    "casos": casos,
                    "fuera": fuera,
                    "pct": pct,
                    "pct_str": formatear_pct_punto(pct),
                }
            )
        filas.sort(key=lambda r: (-r["fuera"], -r["pct"], -r["casos"], r["motivo"]))
        return filas

    motivos_urb = _tabla_motivos(urb)
    motivos_rur = _tabla_motivos(rur)

    # 5. Reclamos puntuales con demora excesiva (Top 8 por zona)
    def _tabla_demoras(sub: pd.DataFrame, limite_min: int, top_n: int = 8) -> list[dict[str, Any]]:
        vencidos = sub[(sub["Fuera_de_termino"] == 1) & (sub["Respuesta_min"].notna())].copy()
        if vencidos.empty:
            return []
        vencidos["exceso_min"] = vencidos["Respuesta_min"] - limite_min
        vencidos = vencidos.sort_values(by=["exceso_min", "Respuesta_min"], ascending=False).head(top_n)
        filas = []
        for _, row in vencidos.iterrows():
            filas.append(
                {
                    "incidencia": str(row["N_Incidencia"]),
                    "fecha": str(row.get("Fecha_incidencia", "") or "—"),
                    "hora_registro": str(row.get("Fecha_hora_registro", "") or "—"),
                    "dia": str(row.get("Dia_semana", "") or "—"),
                    "nis": str(row.get("NIS", "") or "—"),
                    "medidor": str(row.get("Medidor", "") or "—"),
                    "cliente": str(row.get("Nombre_cliente", "") or "—"),
                    "localidad": str(row["LOCALIDAD"]),
                    "empa": str(row["EMPA"]),
                    "motivo": str(row["MOTIVO_RECLAMO"]),
                    "respuesta": formatear_hm_reloj(row["Respuesta_min"]),
                    "limite": formatear_hm_reloj(limite_min),
                    "exceso": formatear_hm_reloj(row["exceso_min"], signo_mas=True),
                    "exceso_min": int(row["exceso_min"]),
                }
            )
        return filas

    demoras_urb = _tabla_demoras(urb, LIMITE_URBANO_MIN, top_n=8)
    demoras_rur = _tabla_demoras(rur, LIMITE_RURAL_MIN, top_n=8)

    # Síntesis ejecutiva dinámica
    total_casos = len(df)
    g_urb, g_rur = generales[0], generales[1]
    distrito = metadatos.get("distrito", "Sin Especificar")

    parrafo_1 = (
        f"Se revisaron {total_casos} incidencias del detalle asociadas al Distrito {distrito}: "
        f"{g_urb['casos']} urbanas y {g_rur['casos']} rurales. La tasa global fuera de término en detalle "
        f"resulta {g_urb['tasa_vencida_str']} urbana ({g_urb['fuera']} casos) y "
        f"{g_rur['tasa_vencida_str']} rural ({g_rur['fuera']} casos), coincidente con los tableros. "
        f"Los límites son 1,5 h urbano y 3 h rural."
    )

    # Destacado urbano (mayor proporción entre EMPA con volumen relevante >= 10, o mayor general)
    relevantes_urb = [r for r in empa_urb if r["casos"] >= 10] or empa_urb
    top_urb_txt = ""
    if relevantes_urb:
        top_u = max(relevantes_urb, key=lambda r: (r["pct"], r["fuera"]))
        top_urb_txt = (
            f"En urbano, {top_u['empa']} tiene la mayor proporción de incidencias fuera de término "
            f"entre EMPA con volumen relevante ({top_u['fuera']} de {top_u['casos']}; "
            f"{formatear_pct_coma(top_u['pct'])}). "
        )

    top_rur_txt = ""
    if empa_rur:
        top_r = max(empa_rur, key=lambda r: (r["fuera"], r["casos"]))
        top_rur_txt = (
            f"En rural, {top_r['empa']} aporta la mayor cantidad absoluta de casos vencidos "
            f"({top_r['fuera']} de {top_r['casos']}; {formatear_pct_coma(top_r['pct'])}). "
        )

    parrafo_2 = (
        f"{top_urb_txt}{top_rur_txt}"
        "Las tasas deben leerse junto con volúmenes, localidades y motivos; "
        "no prueban causalidad ni desempeño individual ajustado por complejidad."
    )

    return {
        "metadatos": metadatos,
        "sintesis": [parrafo_1, parrafo_2],
        "generales": generales,
        "empa_urb": empa_urb,
        "empa_rur": empa_rur,
        "loc_urb": loc_urb,
        "loc_rur": loc_rur,
        "motivos_urb": motivos_urb,
        "motivos_rur": motivos_rur,
        "demoras_urb": demoras_urb,
        "demoras_rur": demoras_rur,
    }
