"""Generación de gráficos comparativos horizontales por EMPA/guardia."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


COLOR_ROJO = "#C6413C"    # > 25%
COLOR_AMBAR = "#E09F3E"   # > 20% y <= 25%
COLOR_VERDE = "#2A9D6F"   # <= 20%


def _color_por_tasa(pct: float) -> str:
    if pct > 25.0:
        return COLOR_ROJO
    if pct > 20.0:
        return COLOR_AMBAR
    return COLOR_VERDE


def generar_grafico_empa(
    datos_empa: list[dict[str, Any]],
    titulo: str,
    ruta_salida: str | Path,
) -> Path | None:
    """Genera un gráfico de barras horizontales con tasa fuera de término por EMPA."""
    if not datos_empa:
        return None

    # Ordenar por % descendente para el gráfico (mayor arriba)
    ordenados = sorted(datos_empa, key=lambda r: (r["pct"], r["fuera"]), reverse=True)
    # Invertir para que el mayor quede arriba en barh
    ordenados_plot = list(reversed(ordenados))

    etiquetas = [r["empa"] for r in ordenados_plot]
    valores = [r["pct"] for r in ordenados_plot]
    colores = [_color_por_tasa(v) for v in valores]
    textos = [f"{r['pct']:.1f}%  ({r['fuera']}/{r['casos']})" for r in ordenados_plot]

    n = len(etiquetas)
    alto = max(2.4, 0.55 * n + 1.1)
    fig, ax = plt.subplots(figsize=(7.2, alto), dpi=300)

    bars = ax.barh(etiquetas, valores, color=colores, height=0.58, edgecolor="none", zorder=3)

    max_val = max(valores) if valores else 50.0
    # Eje X con margen derecho holgado para las etiquetas
    x_limit = max(55.0, ((int(max_val) // 10) + 2) * 10.0)
    ax.set_xlim(0, x_limit)

    ax.set_title(titulo, fontsize=10.5, pad=10, color="#1A1A1A", fontweight="normal")
    ax.set_xlabel("Casos fuera de término (% del total del EMPA)", fontsize=8.5, color="#1A1A1A", labelpad=6)

    ax.tick_params(axis="y", labelsize=8.5, colors="#1A1A1A", length=3)
    ax.tick_params(axis="x", labelsize=8.5, colors="#1A1A1A", length=3)

    ax.grid(axis="x", linestyle="-", linewidth=0.5, color="#E6E9EC", zorder=0)
    ax.set_axisbelow(True)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color("#333333")
    ax.spines["bottom"].set_linewidth(0.7)

    offset = x_limit * 0.018
    for bar, txt in zip(bars, textos):
        w = bar.get_width()
        y_center = bar.get_y() + bar.get_height() / 2.0
        ax.text(
            w + offset,
            y_center,
            txt,
            va="center",
            ha="left",
            fontsize=8.2,
            color="#222222",
        )

    plt.tight_layout()
    out_path = Path(ruta_salida)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path), dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path
