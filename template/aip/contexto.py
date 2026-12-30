"""Contexto en tres niveles: holding (políticas DAGMA), workflow y unidad.

Cada fragmento se identifica por archivo y se calcula un hash del conjunto, que queda en la traza:
así se puede reconstruir qué contexto usó cada ejecución.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from .config import Proyecto

NIVELES = ("holding", "workflow", "unidad")


def archivos_contexto(proyecto: Proyecto, niveles, unidad: str | None) -> list[Path]:
    out: list[Path] = []
    for nivel in niveles:
        if nivel == "unidad":
            if not unidad:
                continue
            base = proyecto.ruta("contexto", "unidades", unidad)
        else:
            base = proyecto.ruta("contexto", nivel)
        if base.exists():
            out += sorted(p for p in base.rglob("*.md") if p.is_file() and p.name.lower() != "readme.md")
    return out


def armar(proyecto: Proyecto, niveles, unidad: str | None) -> tuple[str, list[str], str]:
    """Devuelve (texto, fuentes, hash)."""
    partes, fuentes = [], []
    h = hashlib.sha256()
    for p in archivos_contexto(proyecto, niveles, unidad):
        rel = str(p.relative_to(proyecto.raiz))
        contenido = p.read_text(encoding="utf-8")
        partes.append(f'<fuente archivo="{rel}">\n{contenido.strip()}\n</fuente>')
        fuentes.append(rel)
        h.update(rel.encode())
        h.update(contenido.encode())
    return "\n\n".join(partes), fuentes, h.hexdigest()[:12]
