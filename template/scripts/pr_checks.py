"""Controles de una Pull Request del workflow (los corre .github/workflows/pr-checks.yml).

1. Nombre de rama con prefijo y clave de pedido.
2. Nivel de autonomía del cambio (python -m aip nivel) y aprobaciones que exige:
     nivel 1: ninguna además del CI (publica el referente)
     nivel 2: aprobación de alguien en AIP_APROBADORES_NIVEL2 (owner)
     nivel 3: aprobación de alguien en AIP_APROBADORES_NIVEL3 (mantenedor técnico)
   Si el cambio tiene ítems de nivel 2 y 3, se exigen ambas.
3. Versión subida en VERSION.
4. Reporte en la PR: nivel, requisitos y evaluación antes/después.

Uso en CI:  python scripts/pr_checks.py --base origin/main --rama $HEAD_REF --aprobadores "u1 u2"
Sale con 1 si algún control falla. Escribe el reporte en pr-report.md.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aip import evals, nivel  # noqa: E402
from aip.config import Proyecto  # noqa: E402


def evaluar_pr(p: Proyecto, base: str, rama: str, aprobadores: set[str]) -> tuple[bool, str]:
    fallas, lineas = [], []
    key = p.get("AIP_TICKET_KEY", "PROJ")
    prefijos = "|".join(p.get("AIP_BRANCH_PREFIXES", "cambio feature fix refactor chore docs").split())
    if rama and not re.match(rf"^({prefijos})/{key}-[0-9]+-[a-z0-9][a-z0-9-]*$", rama) and not rama.startswith("dependabot/"):
        fallas.append(f"Rama «{rama}» inválida: <prefijo>/{key}-NN-descripcion")

    items = nivel.clasificar(p, base)
    n = nivel.nivel_maximo(items)
    req = nivel.requisitos(p, base, items)
    niveles = {i.nivel for i in items}
    lineas += [f"## Nivel de autonomía: {n}", "", nivel.DESCRIPCION.get(n, "Sin cambios"), "",
               "| Nivel | Archivo | Motivo |", "|---|---|---|"]
    lineas += [f"| {i.nivel} | `{i.archivo}` | {i.motivo} |" for i in items]
    lineas += ["", "**Requisitos para publicar**", *[f"- {r}" for r in req], ""]

    if any(r.startswith("Subir la versión") for r in req):
        fallas.append(next(r for r in req if r.startswith("Subir la versión")))

    for nv in (2, 3):
        if nv in niveles:
            lista = set(p.get(f"AIP_APROBADORES_NIVEL{nv}", "").split())
            if not lista:
                fallas.append(f"El cambio es de nivel {nv} y AIP_APROBADORES_NIVEL{nv} no está configurado en aip.config")
            elif not (lista & aprobadores):
                quien = "del owner" if nv == 2 else "técnica del mantenedor"
                fallas.append(f"Nivel {nv}: falta la aprobación {quien} (alguno de: {', '.join(sorted(lista))})")

    lineas += [evals.comparar(p, base), ""]
    if fallas:
        lineas = ["## ❌ Controles pendientes", *[f"- {f}" for f in fallas], ""] + lineas
    else:
        lineas = ["## ✅ Controles de autonomía cumplidos", ""] + lineas
    return not fallas, "\n".join(lineas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--rama", default="")
    ap.add_argument("--aprobadores", default="", help="usuarios de GitHub con aprobación vigente en la PR")
    ap.add_argument("--salida", default="pr-report.md")
    a = ap.parse_args()
    p = Proyecto.cargar(Path(__file__).resolve().parents[1])
    ok, rep = evaluar_pr(p, a.base, a.rama, set(a.aprobadores.split()))
    Path(a.salida).write_text(rep, encoding="utf-8")
    print(rep)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
