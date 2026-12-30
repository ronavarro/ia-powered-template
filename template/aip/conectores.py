"""Registro de conectores (integraciones).

Cada conector vive en integraciones/<nombre>.py y expone una variable CONECTOR:

    from aip.conectores import Conector, Accion
    CONECTOR = Conector("archivos", acciones={
        "leer_texto": Accion(funcion, riesgo="lectura"),
        "escribir":   Accion(otra,    riesgo="escritura"),
    })

Riesgos: lectura | escritura | sensible. En modo prueba, las acciones de escritura y sensibles
NO se ejecutan: se registran como simuladas. Las sensibles exigen además un paso humano aprobado
antes en la misma ejecución.
Las credenciales se leen del entorno del host de ejecución, nunca del repositorio.
"""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

RIESGOS = ("lectura", "escritura", "sensible")


@dataclass
class Accion:
    funcion: Callable[..., dict]
    riesgo: str = "lectura"
    descripcion: str = ""

    def __post_init__(self):
        if self.riesgo not in RIESGOS:
            raise ValueError(f"riesgo inválido: {self.riesgo}")


@dataclass
class Conector:
    nombre: str
    acciones: dict = field(default_factory=dict)
    descripcion: str = ""


class ConectorError(RuntimeError):
    pass


def cargar_conectores(directorio: Path) -> dict[str, Conector]:
    out: dict[str, Conector] = {}
    if not directorio.exists():
        return out
    for py in sorted(directorio.glob("*.py")):
        if py.name.startswith("_"):
            continue
        nombre_mod = f"aip_integraciones.{py.stem}_{hashlib.sha1(str(py.resolve()).encode()).hexdigest()[:8]}"
        mod = sys.modules.get(nombre_mod)
        if mod is None:
            spec = importlib.util.spec_from_file_location(nombre_mod, py)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            sys.modules[nombre_mod] = mod
        con = getattr(mod, "CONECTOR", None)
        if isinstance(con, Conector):
            out[con.nombre] = con
    return out
