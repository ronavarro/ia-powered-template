from aip.conectores import Accion, Conector

LLAMADAS = []


def agregar(solicitante, prioridad, _proyecto=None, _unidad=None):
    LLAMADAS.append((solicitante, prioridad, _unidad))
    return {"registrado": True}


def borrar_todo(_proyecto=None, _unidad=None):
    LLAMADAS.clear()
    return {"borrado": True}


CONECTOR = Conector("registro", acciones={
    "agregar": Accion(agregar, riesgo="escritura"),
    "borrar_todo": Accion(borrar_todo, riesgo="sensible"),
})
