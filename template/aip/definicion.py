"""Carga y validación de la definición del workflow: workflow.yaml, reglas, unidades, prompts,
plantillas, contexto y catálogo."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import jsonschema
import yaml

from .config import Proyecto
from .expr import validar_sintaxis

TIPOS_PASO = ("regla", "ia", "humano", "integracion", "salida")
TIPOS_CAMPO = ("texto", "numero", "entero", "booleano", "fecha", "lista", "objeto", "archivo")
MARCADOR_PENDIENTE = re.compile(r"(<!--\s*COMPLETAR|#\s*COMPLETAR|\bCOMPLETAR:)")
ID_RE = r"^[a-z][a-z0-9_]*$"
# Compatibilidad con jsonschema 3.x (los esquemas no usan nada propio de 2020-12).
Validador = getattr(jsonschema, "Draft202012Validator", None) or jsonschema.Draft7Validator

ESQUEMA_WORKFLOW = {
    "type": "object",
    "required": ["id", "nombre", "entrada", "pasos"],
    "additionalProperties": False,
    "properties": {
        "id": {"type": "string", "pattern": r"^WF-[A-Z0-9]+-[0-9]{3}$"},
        "nombre": {"type": "string", "minLength": 3},
        "descripcion": {"type": "string"},
        "entrada": {
            "type": "object", "required": ["campos"], "additionalProperties": False,
            "properties": {
                "campos": {"type": "object", "minProperties": 1, "additionalProperties": {
                    "type": "object", "required": ["tipo"], "additionalProperties": False,
                    "properties": {
                        "tipo": {"enum": list(TIPOS_CAMPO)},
                        "requerido": {"type": "boolean"},
                        "descripcion": {"type": "string"},
                        "valores": {"type": "array"},
                    }}},
                "clave_idempotencia": {"type": "array", "items": {"type": "string"}},
            }},
        "permisos": {"type": "array", "items": {
            "type": "object", "required": ["conector", "acciones"], "additionalProperties": False,
            "properties": {"conector": {"type": "string"},
                           "acciones": {"type": "array", "items": {"type": "string"}, "minItems": 1}}}},
        "limites": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "costo_max_usd": {"type": "number", "minimum": 0},
                "pasos_ia_max": {"type": "integer", "minimum": 0},
                "reintentos_ia": {"type": "integer", "minimum": 0, "maximum": 5},
                "tokens_salida_max": {"type": "integer", "minimum": 100},
            }},
        "pasos": {"type": "array", "minItems": 1, "items": {
            "type": "object", "required": ["id", "tipo"],
            "properties": {
                "id": {"type": "string", "pattern": ID_RE},
                "tipo": {"enum": list(TIPOS_PASO)},
                "descripcion": {"type": "string"},
                "cuando": {"type": "string"},
                # regla
                "validaciones": {"type": "array", "items": {
                    "type": "object", "required": ["expr", "mensaje"], "additionalProperties": False,
                    "properties": {"expr": {"type": "string"}, "mensaje": {"type": "string"},
                                   "severidad": {"enum": ["error", "advertencia"]}}}},
                "calculos": {"type": "object", "additionalProperties": {"type": "string"}},
                # ia
                "prompt": {"type": "string"},
                "contexto": {"type": "array", "items": {"enum": ["holding", "workflow", "unidad"]}},
                "datos": {"type": "object"},
                "salida_esquema": {"type": "object"},
                # humano
                "rol": {"type": "string"},
                "pregunta": {"type": "string"},
                "si_rechaza": {"enum": ["terminar", "continuar"]},
                # integracion
                "conector": {"type": "string"},
                "accion": {"type": "string"},
                "parametros": {"type": "object"},
                # salida
                "plantilla": {"type": "string"},
                "archivo": {"type": "string"},
            }}},
    },
}

ESQUEMA_REGLA = {
    "type": "object", "required": ["valor", "descripcion"], "additionalProperties": False,
    "properties": {
        "valor": {},
        "descripcion": {"type": "string", "minLength": 5},
        "editable_por": {"enum": ["referente", "owner"]},
        "rango": {"type": "array", "minItems": 2, "maxItems": 2},
        "valores_permitidos": {"type": "array"},
        "unidad_medida": {"type": "string"},
    },
}

ESQUEMA_UNIDAD = {
    "type": "object", "required": ["id", "nombre"], "additionalProperties": False,
    "properties": {
        "id": {"type": "string", "pattern": ID_RE},
        "nombre": {"type": "string"},
        "conexiones_habilitadas": {"type": "array", "items": {"type": "string"}},
        "referente": {"type": "string"},
        "owner": {"type": "string"},
        "notas": {"type": "string"},
    },
}

ESQUEMA_CATALOGO = {
    "type": "object",
    "required": ["id", "proposito", "area", "unidades", "owner", "referente", "mantenedor",
                 "autonomia", "kpi", "estado"],
    "properties": {
        "id": {"type": "string"},
        "proposito": {"type": "string"},
        "area": {"type": "string"},
        "unidades": {"type": "array", "items": {"type": "string"}},
        "owner": {"type": "string"},
        "referente": {"type": "string"},
        "mantenedor": {"type": "string"},
        "soporte": {"type": "string"},
        "autonomia": {"type": "object"},
        "kpi": {"type": "array"},
        "estado": {"enum": ["relevamiento", "construccion", "piloto", "activo", "pausado", "retirado"]},
        "costo_mensual_estimado_usd": {"type": ["number", "null"]},
        "template": {"type": "object"},
    },
}


@dataclass
class Problema:
    nivel: str  # error | pendiente | advertencia
    donde: str
    mensaje: str

    def __str__(self):
        return f"[{self.nivel.upper()}] {self.donde}: {self.mensaje}"


@dataclass
class Definicion:
    proyecto: Proyecto
    workflow: dict
    reglas_base: dict = field(default_factory=dict)
    unidades: dict = field(default_factory=dict)
    catalogo: dict = field(default_factory=dict)

    @property
    def id(self):
        return self.workflow.get("id")

    @property
    def version(self):
        f = self.proyecto.ruta("VERSION")
        return f.read_text(encoding="utf-8").strip() if f.exists() else "0.0.0"

    def reglas_para(self, unidad: str | None) -> dict:
        """Valores de reglas: base + override de la unidad (reglas/<unidad>.yaml)."""
        valores = {k: v.get("valor") for k, v in self.reglas_base.items()}
        if unidad:
            ov = _leer_yaml(self.proyecto.ruta("reglas", f"{unidad}.yaml")) or {}
            for k, v in ov.items():
                valores[k] = v.get("valor") if isinstance(v, dict) else v
        return valores


def _leer_yaml(path: Path):
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def cargar(proyecto: Proyecto) -> Definicion:
    wf = _leer_yaml(proyecto.ruta("workflow", "workflow.yaml"))
    if not isinstance(wf, dict):
        raise FileNotFoundError("No se encontró workflow/workflow.yaml o está vacío")
    reglas = _leer_yaml(proyecto.ruta("reglas", "base.yaml")) or {}
    unidades = {}
    for p in sorted(proyecto.ruta("unidades").glob("*.yaml")) if proyecto.ruta("unidades").exists() else []:
        u = _leer_yaml(p) or {}
        if isinstance(u, dict) and u.get("id"):
            unidades[u["id"]] = u
    catalogo = _leer_yaml(proyecto.ruta("catalogo.yaml")) or {}
    return Definicion(proyecto, wf, reglas, unidades, catalogo)


def validar(proyecto: Proyecto) -> list[Problema]:
    """Validación completa. Errores bloquean; pendientes indican plantilla sin completar."""
    probs: list[Problema] = []
    try:
        d = cargar(proyecto)
    except (FileNotFoundError, yaml.YAMLError) as e:
        return [Problema("error", "workflow/workflow.yaml", str(e))]

    def err(donde, msg):
        probs.append(Problema("error", donde, msg))

    # 1. Esquema del workflow
    for e in Validador(ESQUEMA_WORKFLOW).iter_errors(d.workflow):
        err("workflow.yaml", f"{'/'.join(map(str, e.path)) or '(raíz)'}: {e.message}")
    if probs:
        return probs

    wf = d.workflow
    if not re.match(r"^\d+\.\d+\.\d+$", d.version):
        err("VERSION", f"versión inválida «{d.version}» (formato MAYOR.MENOR.PARCHE)")
    ids = [p["id"] for p in wf["pasos"]]
    for dup in {i for i in ids if ids.count(i) > 1}:
        err("workflow.yaml", f"paso repetido: {dup}")

    permisos = {(p["conector"], a) for p in wf.get("permisos", []) for a in p["acciones"]}
    campos = wf["entrada"]["campos"]
    for c in wf["entrada"].get("clave_idempotencia", []):
        if c not in campos:
            err("workflow.yaml", f"clave_idempotencia usa un campo inexistente: {c}")

    # 2. Pasos
    for i, paso in enumerate(wf["pasos"]):
        donde = f"workflow.yaml › pasos › {paso['id']}"
        t = paso["tipo"]
        requeridos = {"ia": ["prompt", "salida_esquema"], "humano": ["rol", "pregunta"],
                      "integracion": ["conector", "accion"], "salida": ["plantilla", "archivo"]}.get(t, [])
        for r in requeridos:
            if r not in paso:
                err(donde, f"falta «{r}» para un paso de tipo {t}")
        if t == "regla" and not (paso.get("validaciones") or paso.get("calculos")):
            err(donde, "un paso de regla necesita validaciones o calculos")
        exprs = [paso.get("cuando")] + [v["expr"] for v in paso.get("validaciones", [])] \
            + list(paso.get("calculos", {}).values())
        exprs += _expresiones_en(paso.get("datos", {})) + _expresiones_en(paso.get("parametros", {}))
        for ex in filter(None, exprs):
            m = validar_sintaxis(ex)
            if m:
                err(donde, f"expresión inválida «{ex}»: {m}")
        if t == "ia":
            pr = proyecto.ruta(paso.get("prompt", ""))
            if not pr.is_file():
                err(donde, f"no existe el prompt {paso.get('prompt')}")
            try:
                Validador.check_schema(paso.get("salida_esquema", {}))
            except jsonschema.SchemaError as e:
                err(donde, f"salida_esquema inválido: {e.message}")
        if t == "salida" and not proyecto.ruta(paso.get("plantilla", "")).is_file():
            err(donde, f"no existe la plantilla {paso.get('plantilla')}")
        if t == "integracion" and (paso.get("conector"), paso.get("accion")) not in permisos:
            err(donde, f"la acción {paso.get('conector')}.{paso.get('accion')} no está en «permisos» "
                       "(agregarla es un cambio de nivel 3)")

    # 3. Reglas
    for nombre, regla in (d.reglas_base or {}).items():
        donde = f"reglas/base.yaml › {nombre}"
        if not re.match(ID_RE, str(nombre)):
            err(donde, "nombre de regla inválido (minúsculas, números y _)")
        for e in Validador(ESQUEMA_REGLA).iter_errors(regla or {}):
            err(donde, e.message)
        if isinstance(regla, dict):
            fuera = _fuera_de_rango(regla.get("valor"), regla)
            if fuera:
                err(donde, fuera)
    for uid in d.unidades:
        ov = _leer_yaml(proyecto.ruta("reglas", f"{uid}.yaml")) or {}
        for nombre, v in ov.items():
            donde = f"reglas/{uid}.yaml › {nombre}"
            if nombre not in d.reglas_base:
                err(donde, "la unidad redefine una regla que no existe en reglas/base.yaml")
                continue
            valor = v.get("valor") if isinstance(v, dict) else v
            fuera = _fuera_de_rango(valor, d.reglas_base[nombre])
            if fuera:
                err(donde, fuera)

    # 4. Unidades
    if not d.unidades:
        err("unidades/", "no hay ninguna unidad configurada")
    conectores_wf = {p["conector"] for p in wf.get("permisos", [])}
    for uid, u in d.unidades.items():
        for e in Validador(ESQUEMA_UNIDAD).iter_errors(u):
            err(f"unidades/{uid}.yaml", e.message)
        for c in u.get("conexiones_habilitadas", []):
            if c not in conectores_wf:
                probs.append(Problema("advertencia", f"unidades/{uid}.yaml",
                                      f"conexión «{c}» habilitada pero el workflow no la usa"))

    # 5. Catálogo
    for e in Validador(ESQUEMA_CATALOGO).iter_errors(d.catalogo or {}):
        err("catalogo.yaml", e.message)
    if d.catalogo and d.catalogo.get("id") != wf["id"]:
        err("catalogo.yaml", f"el id del catálogo ({d.catalogo.get('id')}) no coincide con el workflow ({wf['id']})")

    # 6. Pendientes de completar (plantilla sin terminar)
    for patron in ("workflow/*.yaml", "reglas/*.yaml", "unidades/*.yaml", "catalogo.yaml", "aip.config",
                   "prompts/**/*.md", "plantillas/**/*", "contexto/**/*.md", "CLAUDE.md",
                   "docs/proceso/*.md", "docs/operacion/*.md"):
        for p in proyecto.raiz.glob(patron):
            if p.is_file():
                for n, linea in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if MARCADOR_PENDIENTE.search(linea):
                        probs.append(Problema("pendiente", f"{p.relative_to(proyecto.raiz)}:{n}",
                                              linea.strip()[:100]))
    return probs


def _expresiones_en(valor) -> list[str]:
    if isinstance(valor, str) and valor.startswith("="):
        return [valor[1:]]
    if isinstance(valor, dict):
        return [e for v in valor.values() for e in _expresiones_en(v)]
    if isinstance(valor, list):
        return [e for v in valor for e in _expresiones_en(v)]
    return []


def _fuera_de_rango(valor, regla: dict) -> str | None:
    rango = regla.get("rango")
    if rango and isinstance(valor, (int, float)):
        lo, hi = rango
        if (lo is not None and valor < lo) or (hi is not None and valor > hi):
            return f"valor {valor} fuera del rango permitido {rango}"
    permitidos = regla.get("valores_permitidos")
    if permitidos is not None:
        vals = valor if isinstance(valor, list) else [valor]
        malos = [v for v in vals if v not in permitidos]
        if malos:
            return f"valores no permitidos {malos}; permitidos: {permitidos}"
    return None
