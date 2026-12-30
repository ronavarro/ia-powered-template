"""Clasificación de un cambio por nivel de autonomía.

  Nivel 1 — Contexto y presentación: objetivos, glosario, tono, estructura del reporte, casos de
            evaluación nuevos y valores de reglas que el referente puede mover dentro de su rango.
            Publica el referente cuando las evaluaciones pasan.
  Nivel 2 — Reglas del proceso: umbrales fuera de rango o reservados al owner, prompts,
            clasificación, frecuencia, cambios a casos de evaluación existentes.
            Valida el owner; revisión técnica si altera alcance u operación.
  Nivel 3 — Capacidades y accesos: pasos, conexiones, permisos, unidades, código, CI.
            Revisión técnica + autorización del dueño de datos/sistema (+ Seguridad según riesgo).

Las rutas de cada nivel se configuran en aip.config (AIP_NIVEL1_PATHS, AIP_NIVEL2_PATHS);
todo lo demás es nivel 3.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass

import yaml

from .config import Proyecto

DESCRIPCION = {
    1: "Contexto y presentación — publica el referente con evaluaciones en verde",
    2: "Reglas del proceso — valida el owner; revisión técnica si cambia alcance u operación",
    3: "Capacidades y accesos — revisión técnica y autorización del dueño de datos/sistema",
}


@dataclass
class Item:
    archivo: str
    estado: str
    nivel: int
    motivo: str


def _git(raiz, *args) -> str:
    r = subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or f"git {' '.join(args)} falló")
    return r.stdout


def _yaml_en_ref(raiz, ref, ruta):
    try:
        return yaml.safe_load(_git(raiz, "show", f"{ref}:{ruta}")) or {}
    except RuntimeError:
        return None


def clasificar(p: Proyecto, base: str) -> list[Item]:
    n1 = re.compile(p.get("AIP_NIVEL1_PATHS", r"^(contexto/workflow|contexto/unidades|plantillas)/|^VERSION$"))
    n2 = re.compile(p.get("AIP_NIVEL2_PATHS", r"^(reglas|prompts|evals/casos)/"))
    protegido = re.compile(p.get("AIP_PROTECTED_PATHS", r"^$"))
    salida = _git(p.raiz, "diff", "--name-status", "--no-renames", base)
    salida += "".join(f"A\t{f}\n" for f in _git(p.raiz, "ls-files", "--others", "--exclude-standard").splitlines())
    items: list[Item] = []
    reglas_base_actual = (yaml.safe_load(p.ruta("reglas", "base.yaml").read_text(encoding="utf-8"))
                          if p.ruta("reglas", "base.yaml").exists() else {}) or {}
    for linea in salida.splitlines():
        if not linea.strip():
            continue
        estado, archivo = linea.split("\t", 1)
        if protegido.search(archivo):
            items.append(Item(archivo, estado, 3, "ruta protegida (controles, CI o configuración)"))
        elif archivo.startswith("evals/casos/") and estado == "A":
            items.append(Item(archivo, estado, 1, "caso de evaluación nuevo (agrega ejemplos, no afloja controles)"))
        elif archivo.startswith("reglas/") and archivo.endswith(".yaml") and estado == "M":
            items.extend(_clasificar_reglas(p, base, archivo, reglas_base_actual))
        elif n1.search(archivo):
            items.append(Item(archivo, estado, 1, "contexto o presentación"))
        elif n2.search(archivo):
            items.append(Item(archivo, estado, 2, "regla, prompt o caso de evaluación existente"))
        else:
            items.append(Item(archivo, estado, 3, "definición, conexiones, permisos, código u operación"))
    return items


def _clasificar_reglas(p, base, archivo, meta_actual) -> list[Item]:
    antes = _yaml_en_ref(p.raiz, base, archivo) or {}
    despues = yaml.safe_load(p.ruta(archivo).read_text(encoding="utf-8")) or {}
    meta_base = _yaml_en_ref(p.raiz, base, "reglas/base.yaml") or {}
    items = []
    for nombre in sorted(set(antes) | set(despues)):
        va, vd = antes.get(nombre), despues.get(nombre)
        if va == vd:
            continue
        donde = f"{archivo} › {nombre}"
        if va is None or vd is None:
            items.append(Item(donde, "M", 2, "regla agregada o eliminada"))
            continue
        da = va if isinstance(va, dict) else {"valor": va}
        dd = vd if isinstance(vd, dict) else {"valor": vd}
        otros = {k for k in set(da) | set(dd) if k != "valor" and da.get(k) != dd.get(k)}
        if otros:
            items.append(Item(donde, "M", 2, f"cambia la definición de la regla ({', '.join(sorted(otros))})"))
            continue
        meta = meta_base.get(nombre) or meta_actual.get(nombre) or {}
        if meta.get("editable_por") != "referente":
            items.append(Item(donde, "M", 2, "regla reservada al owner"))
            continue
        nuevo = dd.get("valor")
        rango, permitidos = meta.get("rango"), meta.get("valores_permitidos")
        dentro = True
        if rango and isinstance(nuevo, (int, float)):
            lo, hi = rango
            dentro = (lo is None or nuevo >= lo) and (hi is None or nuevo <= hi)
        if permitidos is not None:
            vals = nuevo if isinstance(nuevo, list) else [nuevo]
            dentro = dentro and all(v in permitidos for v in vals)
        if not rango and permitidos is None:
            dentro = False
        if dentro:
            items.append(Item(donde, "M", 1, f"valor {da.get('valor')} → {nuevo}, dentro de lo permitido al referente"))
        else:
            items.append(Item(donde, "M", 2, f"valor {da.get('valor')} → {nuevo}, fuera del rango del referente"))
    return items


def nivel_maximo(items: list[Item]) -> int:
    return max((i.nivel for i in items), default=0)


def version_cambiada(p: Proyecto, base: str) -> tuple[str | None, str | None]:
    try:
        antes = _git(p.raiz, "show", f"{base}:VERSION").strip()
    except RuntimeError:
        antes = None
    f = p.ruta("VERSION")
    actual = f.read_text(encoding="utf-8").strip() if f.exists() else None
    return antes, actual


def _semver(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0, 0, 0)


def requisitos(p: Proyecto, base: str, items: list[Item]) -> list[str]:
    n = nivel_maximo(items)
    req = []
    if n == 0:
        return ["Sin cambios respecto de la base."]
    antes, actual = version_cambiada(p, base)
    if antes is not None and _semver(actual) <= _semver(antes):
        req.append(f"Subir la versión en el archivo VERSION (hoy {actual}, base {antes}): "
                   "PATCH para nivel 1, MINOR para nivel 2, MAJOR si cambia el contrato de entrada/salida.")
    req.append("Evaluaciones en verde y comparación antes/después adjunta a la PR.")
    if n >= 2:
        req.append("Aprobación del owner de negocio en la PR.")
    if n >= 3:
        req.append("Revisión técnica del mantenedor y autorización del dueño de datos/sistema.")
    if any(i.archivo.startswith("contexto/") for i in items):
        req.append("Si el cambio de contexto modifica una definición o un cálculo vigente, tratarlo como nivel 2.")
    return req
