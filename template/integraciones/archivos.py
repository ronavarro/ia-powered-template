"""Conector «archivos»: lectura de archivos de entrada desde una carpeta autorizada.

Sirve para el primer piloto, cuando la entrada llega como archivo (Excel exportado a CSV, texto de
un contrato, etc.) antes de tener una integración con el sistema de origen.

La carpeta se configura en el host de ejecución con AIP_DIR_ENTRADAS (por defecto: entradas/,
fuera de git). Nunca se lee fuera de esa carpeta.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

from aip.conectores import Accion, Conector, ConectorError


def _carpeta(_proyecto) -> Path:
    return (_proyecto.raiz / os.environ.get("AIP_DIR_ENTRADAS", "entradas")).resolve()


def _ruta_segura(_proyecto, archivo: str) -> Path:
    base = _carpeta(_proyecto)
    ruta = (base / archivo).resolve()
    if not ruta.is_relative_to(base):
        raise ConectorError(f"Ruta fuera de la carpeta autorizada: {archivo}")
    if not ruta.is_file():
        raise ConectorError(f"No existe el archivo {archivo} en {base.name}/")
    return ruta


def leer_texto(archivo: str, max_caracteres: int = 100_000, _proyecto=None, _unidad=None) -> dict:
    texto = _ruta_segura(_proyecto, archivo).read_text(encoding="utf-8", errors="replace")
    return {"archivo": archivo, "texto": texto[:max_caracteres], "truncado": len(texto) > max_caracteres}


def leer_csv(archivo: str, separador: str = ",", max_filas: int = 5000, _proyecto=None, _unidad=None) -> dict:
    ruta = _ruta_segura(_proyecto, archivo)
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f, delimiter=separador))
    return {"archivo": archivo, "columnas": list(filas[0].keys()) if filas else [],
            "filas": filas[:max_filas], "total_filas": len(filas), "truncado": len(filas) > max_filas}


CONECTOR = Conector(
    "archivos",
    descripcion="Lectura de archivos de entrada desde una carpeta autorizada",
    acciones={
        "leer_texto": Accion(leer_texto, riesgo="lectura", descripcion="Texto de un archivo"),
        "leer_csv": Accion(leer_csv, riesgo="lectura", descripcion="Filas de un CSV"),
    },
)
