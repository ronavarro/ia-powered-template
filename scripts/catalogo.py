"""Catálogo DAGMA de workflows del Motor 2.

Lee el catalogo.yaml, VERSION y .aip-version de cada repo de workflow y arma una tabla única:
ID, propósito, área, unidades, owner, referente, mantenedor, versión activa, versión de la base,
autonomía, KPI, estado y costo.

  python scripts/catalogo.py ../wf-legales-contratos ../wf-marketing-medios > catalogo.md
  python scripts/catalogo.py --csv ../wf-* > catalogo.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import yaml

COLUMNAS = ["id", "proposito", "area", "unidades", "estado", "version", "base", "owner", "referente",
            "mantenedor", "soporte", "kpi", "costo_mensual_estimado_usd", "repo"]


def ficha(repo: Path) -> dict:
    cat = yaml.safe_load((repo / "catalogo.yaml").read_text(encoding="utf-8")) or {}
    version = (repo / "VERSION").read_text(encoding="utf-8").strip() if (repo / "VERSION").exists() else ""
    base = ""
    if (repo / ".aip-version").exists():
        kv = dict(line.split("=", 1) for line in (repo / ".aip-version").read_text().splitlines() if "=" in line)
        base = kv.get("version", "")
    return {
        "id": cat.get("id", ""), "proposito": cat.get("proposito", ""), "area": cat.get("area", ""),
        "unidades": ", ".join(cat.get("unidades") or []), "estado": cat.get("estado", ""),
        "version": version, "base": base, "owner": cat.get("owner", ""), "referente": cat.get("referente", ""),
        "mantenedor": cat.get("mantenedor", ""), "soporte": cat.get("soporte", ""),
        "kpi": "; ".join(cat.get("kpi") or []), "costo_mensual_estimado_usd": cat.get("costo_mensual_estimado_usd") or "",
        "repo": repo.name,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repos", nargs="+")
    ap.add_argument("--csv", action="store_true")
    a = ap.parse_args()
    filas, errores = [], []
    for r in a.repos:
        p = Path(r)
        if not (p / "catalogo.yaml").exists():
            errores.append(f"{r}: sin catalogo.yaml")
            continue
        filas.append(ficha(p))
    if a.csv:
        w = csv.DictWriter(sys.stdout, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)
    else:
        print("| " + " | ".join(COLUMNAS) + " |")
        print("|" + "---|" * len(COLUMNAS))
        for f in filas:
            print("| " + " | ".join(str(f[c]).replace("|", "/") for c in COLUMNAS) + " |")
    for e in errores:
        print(e, file=sys.stderr)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
