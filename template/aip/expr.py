"""Evaluador seguro de expresiones para reglas, condiciones y checks de evaluación.

Las reglas las edita gente de negocio: no se usa eval(). Se recorre el AST y solo se permite un
subconjunto acotado: literales, nombres del espacio de datos, acceso con punto o corchetes,
aritmética, comparaciones, and/or/not, if-else en línea y un puñado de funciones seguras.

Ejemplos válidos:
    entrada.monto > reglas.umbral_aprobacion
    contiene(pasos.analizar.resumen, "riesgo") and not calc.urgente
    redondear(entrada.inversion / entrada.conversiones, 2) if entrada.conversiones else None
"""
from __future__ import annotations

import ast
import operator
import re
from typing import Any


class ExprError(ValueError):
    pass


def _contiene(a, b):
    if a is None or b is None:
        return False
    if isinstance(a, str) and isinstance(b, str):
        return b.lower() in a.lower()
    return b in a


def _coincide(texto, patron):
    return texto is not None and re.search(patron, str(texto)) is not None


def _vacio(x):
    return x is None or (hasattr(x, "__len__") and len(x) == 0)


FUNCIONES = {
    "len": len, "min": min, "max": max, "abs": abs, "sum": sum, "any": any, "all": all,
    "round": round, "redondear": round,
    "contiene": _contiene, "coincide": _coincide, "vacio": _vacio,
    "minusculas": lambda s: None if s is None else str(s).lower(),
    "numero": lambda x: None if x in (None, "") else float(x),
    "texto": lambda x: "" if x is None else str(x),
}

_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
}
_CMPOPS = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
    ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
    ast.Is: operator.is_, ast.IsNot: operator.is_not,
}

MAX_LEN = 500


def evaluar(expr: str, datos: dict) -> Any:
    if not isinstance(expr, str):
        return expr
    if len(expr) > MAX_LEN:
        raise ExprError(f"Expresión demasiado larga ({len(expr)} > {MAX_LEN})")
    try:
        arbol = ast.parse(expr.strip(), mode="eval")
    except SyntaxError as e:
        raise ExprError(f"Sintaxis inválida en «{expr}»: {e.msg}") from None
    return _Eval(datos, expr).visit(arbol.body)


def validar_sintaxis(expr: str) -> str | None:
    """Devuelve un mensaje de error si la expresión no es aceptable, o None."""
    try:
        arbol = ast.parse(str(expr).strip(), mode="eval")
        _Chequeo().visit(arbol)
    except (SyntaxError, ExprError) as e:
        return str(e)
    return None


class _Chequeo(ast.NodeVisitor):
    PERMITIDOS = (
        ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.UAdd,
        ast.BinOp, ast.Compare, ast.IfExp, ast.Name, ast.Load, ast.Attribute, ast.Subscript,
        ast.Constant, ast.List, ast.Tuple, ast.Call, *_BINOPS.keys(), *_CMPOPS.keys(),
    )

    def generic_visit(self, node):
        if not isinstance(node, self.PERMITIDOS):
            raise ExprError(f"Elemento no permitido: {type(node).__name__}")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in FUNCIONES or node.keywords:
                raise ExprError("Solo se permiten llamadas a: " + ", ".join(sorted(FUNCIONES)))
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise ExprError("Atributos con '_' no permitidos")
        super().generic_visit(node)


class _Eval:
    def __init__(self, datos: dict, fuente: str):
        self.datos = datos
        self.fuente = fuente

    def visit(self, node):
        metodo = getattr(self, "v_" + type(node).__name__, None)
        if metodo is None:
            raise ExprError(f"Elemento no permitido en «{self.fuente}»: {type(node).__name__}")
        return metodo(node)

    def v_Constant(self, n):
        return n.value

    def v_List(self, n):
        return [self.visit(e) for e in n.elts]

    v_Tuple = v_List

    def v_Name(self, n):
        if n.id in ("None", "True", "False"):
            return {"None": None, "True": True, "False": False}[n.id]
        if n.id in self.datos:
            return self.datos[n.id]
        raise ExprError(f"Nombre desconocido «{n.id}» en «{self.fuente}». "
                        f"Disponibles: {', '.join(sorted(self.datos))}")

    def v_Attribute(self, n):
        if n.attr.startswith("_"):
            raise ExprError("Atributos con '_' no permitidos")
        base = self.visit(n.value)
        return _obtener(base, n.attr, self.fuente)

    def v_Subscript(self, n):
        base = self.visit(n.value)
        idx = self.visit(n.slice)
        try:
            return base[idx]
        except (KeyError, IndexError, TypeError):
            return None

    def v_BoolOp(self, n):
        if isinstance(n.op, ast.And):
            val = True
            for v in n.values:
                val = self.visit(v)
                if not val:
                    return val
            return val
        val = False
        for v in n.values:
            val = self.visit(v)
            if val:
                return val
        return val

    def v_UnaryOp(self, n):
        v = self.visit(n.operand)
        if isinstance(n.op, ast.Not):
            return not v
        if isinstance(n.op, ast.USub):
            return -v
        if isinstance(n.op, ast.UAdd):
            return +v
        raise ExprError("Operador unario no permitido")

    def v_BinOp(self, n):
        op = _BINOPS.get(type(n.op))
        if op is None:
            raise ExprError(f"Operador no permitido: {type(n.op).__name__}")
        a, b = self.visit(n.left), self.visit(n.right)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and isinstance(n.op, ast.Mult):
            pass
        elif isinstance(n.op, ast.Mult) and (isinstance(a, (str, list)) or isinstance(b, (str, list))):
            raise ExprError("No se permite multiplicar textos o listas")
        try:
            return op(a, b)
        except ZeroDivisionError:
            raise ExprError(f"División por cero en «{self.fuente}»") from None
        except TypeError as e:
            raise ExprError(f"Tipos incompatibles en «{self.fuente}»: {e}") from None

    def v_Compare(self, n):
        izq = self.visit(n.left)
        for op, comp in zip(n.ops, n.comparators):
            der = self.visit(comp)
            fn = _CMPOPS.get(type(op))
            if fn is None:
                raise ExprError("Comparación no permitida")
            try:
                ok = fn(izq, der)
            except TypeError:
                ok = False  # p. ej. None > 5: se considera falso, no error
            if not ok:
                return False
            izq = der
        return True

    def v_IfExp(self, n):
        return self.visit(n.body) if self.visit(n.test) else self.visit(n.orelse)

    def v_Call(self, n):
        if not isinstance(n.func, ast.Name) or n.func.id not in FUNCIONES:
            raise ExprError("Solo se permiten llamadas a: " + ", ".join(sorted(FUNCIONES)))
        if n.keywords:
            raise ExprError("No se permiten argumentos con nombre")
        args = [self.visit(a) for a in n.args]
        try:
            return FUNCIONES[n.func.id](*args)
        except (TypeError, ValueError) as e:
            raise ExprError(f"Error en {n.func.id}() de «{self.fuente}»: {e}") from None


def _obtener(base, clave, fuente):
    if base is None:
        return None
    if isinstance(base, dict):
        if clave in base:
            return base[clave]
        return None
    raise ExprError(f"No se puede leer «{clave}» de un valor {type(base).__name__} en «{fuente}»")


def resolver(valor, datos: dict):
    """Resuelve recursivamente: un string que empieza con '=' es expresión; lo demás es literal."""
    if isinstance(valor, str) and valor.startswith("="):
        return evaluar(valor[1:], datos)
    if isinstance(valor, dict):
        return {k: resolver(v, datos) for k, v in valor.items()}
    if isinstance(valor, list):
        return [resolver(v, datos) for v in valor]
    return valor
