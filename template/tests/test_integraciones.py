"""Pruebas de los conectores de este workflow (sin red: sistemas simulados).

Cada conector nuevo en integraciones/ suma sus pruebas acá: casos felices, errores esperables y
que no lea o escriba fuera de lo autorizado.
"""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from aip.conectores import ConectorError, cargar_conectores  # noqa: E402
from aip.config import Proyecto  # noqa: E402


@pytest.fixture
def archivos(tmp_path, monkeypatch):
    (tmp_path / "entradas").mkdir()
    (tmp_path / "entradas" / "datos.csv").write_text("campo,valor\na,1\nb,2\n", encoding="utf-8")
    (tmp_path / "secreto.txt").write_text("no", encoding="utf-8")
    monkeypatch.delenv("AIP_DIR_ENTRADAS", raising=False)
    return cargar_conectores(RAIZ / "integraciones")["archivos"], Proyecto(tmp_path, {})


def test_lee_csv(archivos):
    con, p = archivos
    r = con.acciones["leer_csv"].funcion("datos.csv", _proyecto=p)
    assert r["total_filas"] == 2 and r["columnas"] == ["campo", "valor"]


def test_no_sale_de_la_carpeta_autorizada(archivos):
    con, p = archivos
    with pytest.raises(ConectorError, match="fuera de la carpeta"):
        con.acciones["leer_texto"].funcion("../secreto.txt", _proyecto=p)


def test_archivo_inexistente(archivos):
    con, p = archivos
    with pytest.raises(ConectorError, match="No existe"):
        con.acciones["leer_texto"].funcion("nada.txt", _proyecto=p)
