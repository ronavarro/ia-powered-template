import sys
from pathlib import Path

import pytest

# El paquete aip vive en la raíz del repo del workflow.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture
def registro(proyecto):
    """Módulo del conector de prueba tal como lo carga el motor, con su lista de llamadas limpia."""
    from aip.motor import Motor
    con = Motor(proyecto).conectores["registro"]
    modulo = sys.modules[con.acciones["agregar"].funcion.__module__]
    modulo.LLAMADAS.clear()
    return modulo
