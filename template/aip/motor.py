"""Motor de ejecución del workflow.

Recorre los pasos de workflow.yaml en orden. Cada paso es de un tipo:

  regla        validaciones y cálculos verificables (sin IA). Los números salen de acá.
  ia           el modelo interpreta y propone sobre la evidencia; salida JSON validada con esquema.
  humano       aprobación de una persona; la ejecución queda en espera hasta la decisión.
  integracion  acción sobre un sistema, solo si está autorizada (permisos + unidad + riesgo).
  salida       documento generado con una plantilla.

Límites operativos aplicados fuera del modelo: pausa, prevención de duplicados, máximo de pasos
de IA, costo máximo por ejecución, reintentos acotados y acciones sensibles con aprobación previa.
"""
from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import jsonschema
import yaml
from jinja2 import StrictUndefined
from jinja2.exceptions import TemplateError
from jinja2.sandbox import SandboxedEnvironment

from . import contexto as ctxmod
from . import llm as llmmod
from .conectores import ConectorError, cargar_conectores
from .config import Proyecto
from .definicion import Definicion, cargar
from .expr import ExprError, evaluar, resolver
from .traza import Traza, ahora, nuevo_id

ESTADOS_FINALES = ("completado", "rechazado", "error", "error_validacion", "cancelado")

INSTRUCCIONES_BASE = (
    "Sos un asistente que ejecuta un paso de un proceso de negocio de DAGMA.\n"
    "Trabajás solo con la evidencia y el contexto provistos. No inventes datos: si falta "
    "información, decilo en la salida. Los números y cálculos ya vienen verificados en los datos; "
    "no los recalcules ni los modifiques. Respondé en español rioplatense.\n"
    "Tu respuesta debe ser ÚNICAMENTE un objeto JSON válido que cumpla el esquema indicado."
)


class EjecucionError(RuntimeError):
    pass


class Duplicado(EjecucionError):
    def __init__(self, run_id):
        super().__init__(f"Ya existe una ejecución con los mismos datos clave: {run_id}. "
                         "Usá --forzar si realmente corresponde repetirla.")
        self.run_id = run_id


class Pausado(EjecucionError):
    pass


@dataclass
class Opciones:
    unidad: str
    modo: str = "real"                 # real | prueba
    proveedor: str = "anthropic"       # anthropic | simulado
    respuestas_ia: dict = field(default_factory=dict)
    aprobaciones: dict = field(default_factory=dict)   # paso -> aprobar|rechazar (evaluaciones)
    forzar: bool = False
    dir_ejecuciones: Path | None = None
    run_id: str | None = None


def _git_version(raiz: Path) -> str:
    try:
        sha = subprocess.run(["git", "-C", str(raiz), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(raiz), "status", "--porcelain"],
                               capture_output=True, text=True, timeout=5).stdout.strip()
        return (sha or "sin-git") + ("-modificado" if sha and dirty else "")
    except (OSError, subprocess.SubprocessError):
        return "sin-git"


def _jinja() -> SandboxedEnvironment:
    env = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False,
                               trim_blocks=True, lstrip_blocks=True)
    env.filters["moneda"] = lambda v, s="$": "—" if v is None else f"{s} {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    env.filters["porcentaje"] = lambda v, d=1: "—" if v is None else f"{float(v) * 100:.{d}f} %".replace(".", ",")
    env.filters["numero"] = lambda v, d=0: "—" if v is None else f"{float(v):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return env


def validar_entrada(definicion: dict, entrada: dict) -> tuple[dict, list[str]]:
    campos = definicion["entrada"]["campos"]
    errores, limpia = [], {}
    desconocidos = set(entrada) - set(campos)
    if desconocidos:
        errores.append(f"Campos no declarados en la entrada: {', '.join(sorted(desconocidos))}")
    for nombre, spec in campos.items():
        v = entrada.get(nombre)
        if v in (None, "", []):
            if spec.get("requerido"):
                errores.append(f"Falta el campo obligatorio «{nombre}»")
            limpia[nombre] = None
            continue
        t = spec["tipo"]
        try:
            if t == "numero":
                v = float(v) if not isinstance(v, (int, float)) or isinstance(v, bool) else v
            elif t == "entero":
                if isinstance(v, bool) or float(v) != int(float(v)):
                    raise ValueError
                v = int(float(v))
            elif t == "booleano":
                if isinstance(v, str):
                    v = {"si": True, "sí": True, "true": True, "no": False, "false": False}[v.lower()]
                elif not isinstance(v, bool):
                    raise ValueError
            elif t == "fecha":
                date.fromisoformat(str(v))
                v = str(v)
            elif t == "lista" and not isinstance(v, list):
                raise ValueError
            elif t == "objeto" and not isinstance(v, dict):
                raise ValueError
            elif t in ("texto", "archivo"):
                v = str(v)
        except (ValueError, KeyError, TypeError):
            errores.append(f"El campo «{nombre}» debe ser de tipo {t} (recibido: {v!r})")
            continue
        if spec.get("valores") and v not in spec["valores"]:
            errores.append(f"El campo «{nombre}» debe ser uno de {spec['valores']} (recibido: {v!r})")
            continue
        limpia[nombre] = v
    return limpia, errores


class Motor:
    def __init__(self, proyecto: Proyecto, definicion: Definicion | None = None):
        self.p = proyecto
        self.d = definicion or cargar(proyecto)
        self.conectores = cargar_conectores(proyecto.ruta("integraciones"))
        self.jinja = _jinja()

    # ------------------------------------------------------------------ API
    def iniciar(self, entrada: dict, op: Opciones) -> dict:
        wf = self.d.workflow
        if op.modo != "prueba":
            self._verificar_pausa()
        if op.unidad not in self.d.unidades:
            raise EjecucionError(f"Unidad desconocida «{op.unidad}». Configuradas: {', '.join(self.d.unidades) or 'ninguna'}")

        base_dir = op.dir_ejecuciones or self.p.dir_ejecuciones
        run_id = op.run_id or nuevo_id()
        traza = Traza(base_dir / run_id)
        limpia, errores = validar_entrada(wf, entrada)

        clave = None
        if wf["entrada"].get("clave_idempotencia") and op.modo != "prueba":
            clave = "|".join([wf["id"], op.unidad] + [json.dumps(limpia.get(c), sort_keys=True, ensure_ascii=False)
                                                       for c in wf["entrada"]["clave_idempotencia"]])
            previo = self._indice(base_dir).get(clave)
            if previo and not op.forzar:
                raise Duplicado(previo)

        estado = {
            "run_id": run_id, "workflow": wf["id"], "version": self.d.version,
            "git": _git_version(self.p.raiz), "unidad": op.unidad, "modo": op.modo,
            "proveedor": op.proveedor, "modelo": self.p.get("AIP_MODELO") if op.proveedor == "anthropic" else op.proveedor,
            "estado": "en_curso", "inicio": ahora(), "fin": None,
            "entrada": limpia, "calc": {}, "pasos": {}, "ejecutados": [], "omitidos": [],
            "indice": 0, "esperando": None, "aprobaciones": [], "advertencias": [], "errores": [],
            "costo_usd": 0.0, "tokens_entrada": 0, "tokens_salida": 0, "pasos_ia": 0, "salidas": [],
            "contexto": {}, "clave_idempotencia": clave,
            "_respuestas_ia": op.respuestas_ia, "_aprobaciones_auto": op.aprobaciones,
            "_dir": str(base_dir / run_id),
        }
        traza.evento("inicio", workflow=wf["id"], version=self.d.version, git=estado["git"],
                     unidad=op.unidad, modo=op.modo, proveedor=op.proveedor, modelo=estado["modelo"],
                     entrada=limpia)
        if errores:
            return self._terminar(estado, traza, "error_validacion", errores)
        if clave:  # solo las entradas válidas reservan la clave
            idx = self._indice(base_dir)
            idx[clave] = run_id
            (base_dir / "indice.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
        return self._avanzar(estado, traza)

    def reanudar(self, run_id: str, decision: str, por: str, comentario: str = "",
                 dir_ejecuciones: Path | None = None) -> dict:
        if decision not in ("aprobar", "rechazar"):
            raise EjecucionError("La decisión debe ser «aprobar» o «rechazar»")
        if not por.strip():
            raise EjecucionError("Toda aprobación registra quién decide (--por)")
        base_dir = dir_ejecuciones or self.p.dir_ejecuciones
        d = base_dir / run_id
        if not (d / "estado.json").exists():
            raise EjecucionError(f"No existe la ejecución {run_id}")
        estado = Traza.leer_estado(d)
        if estado["estado"] != "esperando_aprobacion":
            raise EjecucionError(f"La ejecución {run_id} no está esperando aprobación (estado: {estado['estado']})")
        if estado["modo"] != "prueba":
            self._verificar_pausa()
        if estado["version"] != self.d.version:
            raise EjecucionError(f"La ejecución empezó con la versión {estado['version']} y la vigente es "
                                 f"{self.d.version}. Cancelala y reiniciala, o reanudala desde esa versión.")
        traza = Traza(d)
        estado["_dir"] = str(d)
        paso = estado["esperando"]["paso"]
        self._registrar_decision(estado, traza, paso, decision, por, comentario)
        estado["esperando"] = None
        estado["estado"] = "en_curso"
        if decision == "rechazar" and self._paso(paso).get("si_rechaza", "terminar") == "terminar":
            return self._terminar(estado, traza, "rechazado", [f"Rechazado en «{paso}» por {por}"])
        estado["indice"] += 1
        return self._avanzar(estado, traza)

    def cancelar(self, run_id: str, por: str, motivo: str, dir_ejecuciones: Path | None = None) -> dict:
        d = (dir_ejecuciones or self.p.dir_ejecuciones) / run_id
        estado = Traza.leer_estado(d)
        if estado["estado"] in ESTADOS_FINALES:
            raise EjecucionError(f"La ejecución ya terminó ({estado['estado']})")
        traza = Traza(d)
        estado["_dir"] = str(d)
        traza.evento("cancelacion", por=por, motivo=motivo)
        return self._terminar(estado, traza, "cancelado", [f"Cancelada por {por}: {motivo}"])

    # ------------------------------------------------------------ internos
    def _verificar_pausa(self):
        if self.p.archivo_pausa.exists():
            motivo = self.p.archivo_pausa.read_text(encoding="utf-8").strip()
            raise Pausado(f"El workflow está PAUSADO. {motivo}")
        if (self.d.catalogo or {}).get("estado") in ("pausado", "retirado"):
            raise Pausado(f"El workflow figura como «{self.d.catalogo['estado']}» en catalogo.yaml")

    def _indice(self, base_dir: Path) -> dict:
        f = base_dir / "indice.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

    def _paso(self, pid: str) -> dict:
        return next(p for p in self.d.workflow["pasos"] if p["id"] == pid)

    def _espacio(self, estado: dict) -> dict:
        u = self.d.unidades.get(estado["unidad"], {})
        return {"entrada": estado["entrada"], "calc": estado["calc"], "pasos": estado["pasos"],
                "reglas": self.d.reglas_para(estado["unidad"]),
                "unidad": {"id": u.get("id"), "nombre": u.get("nombre")}}

    def _avanzar(self, estado: dict, traza: Traza) -> dict:
        pasos = self.d.workflow["pasos"]
        while estado["indice"] < len(pasos):
            paso = pasos[estado["indice"]]
            pid, tipo = paso["id"], paso["tipo"]
            ns = self._espacio(estado)
            try:
                if paso.get("cuando") and not evaluar(paso["cuando"], ns):
                    estado["omitidos"].append(pid)
                    traza.evento("paso_omitido", paso=pid, cuando=paso["cuando"])
                    estado["indice"] += 1
                    continue
                t0 = time.monotonic()
                traza.evento("paso_inicio", paso=pid, tipo=tipo)
                resultado = getattr(self, f"_p_{tipo}")(paso, estado, traza, ns)
            except (ExprError, ConectorError, llmmod.LLMError, TemplateError, EjecucionError) as e:
                traza.evento("paso_error", paso=pid, error=str(e))
                return self._terminar(estado, traza, "error", [f"Paso «{pid}»: {e}"])
            if resultado == "esperar":
                estado["estado"] = "esperando_aprobacion"
                traza.guardar_estado(self._publico(estado))
                return self._publico(estado)
            if resultado in ESTADOS_FINALES:
                return self._terminar(estado, traza, resultado, estado.get("_motivo", []))
            estado["ejecutados"].append(pid)
            traza.evento("paso_fin", paso=pid, duracion_s=round(time.monotonic() - t0, 3))
            estado["indice"] += 1
            traza.guardar_estado(self._publico(estado))
        return self._terminar(estado, traza, "completado", [])

    def _terminar(self, estado, traza, final, mensajes):
        estado["estado"] = final
        if final in ("error", "error_validacion", "cancelado") and estado.get("clave_idempotencia"):
            # Una ejecución fallida o cancelada libera la clave para poder reintentar.
            base = Path(estado["_dir"]).parent
            idx = self._indice(base)
            if idx.get(estado["clave_idempotencia"]) == estado["run_id"]:
                del idx[estado["clave_idempotencia"]]
                (base / "indice.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
        estado["fin"] = ahora()
        estado["errores"] += [m for m in mensajes if m not in estado["errores"]]
        traza.evento("fin", estado=final, mensajes=mensajes, costo_usd=estado["costo_usd"],
                     tokens_entrada=estado["tokens_entrada"], tokens_salida=estado["tokens_salida"])
        pub = self._publico(estado)
        traza.guardar_estado(pub | {"_respuestas_ia": estado.get("_respuestas_ia"),
                                    "_aprobaciones_auto": estado.get("_aprobaciones_auto")})
        return pub

    @staticmethod
    def _publico(estado: dict) -> dict:
        return {k: v for k, v in estado.items() if not k.startswith("_") or k in ("_respuestas_ia", "_aprobaciones_auto")}

    # ---------------------------------------------------------------- pasos
    def _p_regla(self, paso, estado, traza, ns):
        errores = []
        for v in paso.get("validaciones", []):
            if not evaluar(v["expr"], ns):
                if v.get("severidad", "error") == "advertencia":
                    estado["advertencias"].append(v["mensaje"])
                else:
                    errores.append(v["mensaje"])
        for nombre, ex in paso.get("calculos", {}).items():
            estado["calc"][nombre] = evaluar(ex, self._espacio(estado))
        traza.evento("regla", paso=paso["id"], errores=errores, calculos={k: estado["calc"].get(k) for k in paso.get("calculos", {})})
        if errores:
            estado["_motivo"] = errores
            return "error_validacion"
        return "ok"

    def _p_ia(self, paso, estado, traza, ns):
        lim = self.d.workflow.get("limites", {})
        if estado["pasos_ia"] >= lim.get("pasos_ia_max", 10):
            raise EjecucionError(f"Se alcanzó el máximo de pasos de IA ({lim.get('pasos_ia_max', 10)})")
        niveles = paso.get("contexto", list(ctxmod.NIVELES))
        texto_ctx, fuentes, h = ctxmod.armar(self.p, niveles, estado["unidad"])
        datos = resolver(paso.get("datos", {}), ns)
        prompt_txt = self.p.ruta(paso["prompt"]).read_text(encoding="utf-8")
        if prompt_txt.startswith("---"):
            prompt_txt = prompt_txt.split("---", 2)[2]
        cuerpo = self.jinja.from_string(prompt_txt).render(**ns, datos=datos)
        esquema = paso["salida_esquema"]
        sistema = (f"{INSTRUCCIONES_BASE}\n\n<contexto>\n{texto_ctx}\n</contexto>\n\n"
                   f"<esquema_salida>\n{json.dumps(esquema, ensure_ascii=False)}\n</esquema_salida>")
        usuario = f"{cuerpo.strip()}\n\n<datos>\n{json.dumps(datos, ensure_ascii=False, indent=1, default=str)}\n</datos>"

        proveedor = llmmod.crear(estado["proveedor"], self.p.cfg, estado.get("_respuestas_ia"))
        reintentos = lim.get("reintentos_ia", 1)
        ultimo_error = None
        for intento in range(reintentos + 1):
            msg = usuario if not ultimo_error else (
                f"{usuario}\n\nTu respuesta anterior no fue válida: {ultimo_error}. Corregila.")
            r = proveedor.completar(paso["id"], sistema, msg, lim.get("tokens_salida_max", 2000))
            costo = llmmod.costo_usd(self.p.cfg, r.tokens_entrada, r.tokens_salida, estado["proveedor"])
            estado["costo_usd"] = round(estado["costo_usd"] + costo, 6)
            estado["tokens_entrada"] += r.tokens_entrada
            estado["tokens_salida"] += r.tokens_salida
            traza.evento("ia_llamada", paso=paso["id"], intento=intento + 1, modelo=r.modelo,
                         prompt=paso["prompt"], contexto_fuentes=fuentes, contexto_hash=h,
                         tokens_entrada=r.tokens_entrada, tokens_salida=r.tokens_salida, costo_usd=costo)
            estado["contexto"][paso["id"]] = {"hash": h, "fuentes": fuentes}
            if "costo_max_usd" in lim and estado["costo_usd"] > lim["costo_max_usd"]:
                raise EjecucionError(f"Se superó el costo máximo por ejecución (USD {lim['costo_max_usd']})")
            try:
                salida = llmmod.extraer_json(r.texto)
                jsonschema.validate(salida, esquema)
            except (llmmod.LLMError, jsonschema.ValidationError) as e:
                ultimo_error = getattr(e, "message", str(e))
                traza.evento("ia_salida_invalida", paso=paso["id"], intento=intento + 1, error=ultimo_error)
                continue
            estado["pasos"][paso["id"]] = salida
            estado["pasos_ia"] += 1
            return "ok"
        raise llmmod.LLMError(f"La salida del modelo no cumplió el esquema tras {reintentos + 1} intentos: {ultimo_error}")

    def _p_humano(self, paso, estado, traza, ns):
        auto = (estado.get("_aprobaciones_auto") or {}).get(paso["id"])
        if auto:
            self._registrar_decision(estado, traza, paso["id"], auto, "evaluacion", "decisión simulada")
            if auto == "rechazar" and paso.get("si_rechaza", "terminar") == "terminar":
                estado["_motivo"] = [f"Rechazado en «{paso['id']}»"]
                return "rechazado"
            return "ok"
        pregunta = self.jinja.from_string(paso["pregunta"]).render(**ns)
        estado["esperando"] = {"paso": paso["id"], "rol": paso["rol"], "pregunta": pregunta}
        traza.evento("espera_aprobacion", paso=paso["id"], rol=paso["rol"], pregunta=pregunta)
        return "esperar"

    def _registrar_decision(self, estado, traza, pid, decision, por, comentario):
        reg = {"paso": pid, "decision": decision, "por": por, "comentario": comentario, "ts": ahora()}
        estado["aprobaciones"].append(reg)
        estado["pasos"][pid] = {"decision": decision, "por": por, "comentario": comentario}
        traza.evento("aprobacion", **reg)

    def _p_integracion(self, paso, estado, traza, ns):
        con_nombre, acc = paso["conector"], paso["accion"]
        permisos = {(p["conector"], a) for p in self.d.workflow.get("permisos", []) for a in p["acciones"]}
        if (con_nombre, acc) not in permisos:
            raise ConectorError(f"Acción {con_nombre}.{acc} no autorizada en permisos del workflow")
        unidad = self.d.unidades[estado["unidad"]]
        if con_nombre not in unidad.get("conexiones_habilitadas", []):
            raise ConectorError(f"La unidad «{estado['unidad']}» no tiene habilitada la conexión «{con_nombre}»")
        con = self.conectores.get(con_nombre)
        if con is None or acc not in con.acciones:
            raise ConectorError(f"No existe el conector/acción {con_nombre}.{acc} en integraciones/")
        accion = con.acciones[acc]
        if accion.riesgo == "sensible" and not any(a["decision"] == "aprobar" for a in estado["aprobaciones"]):
            raise ConectorError(f"{con_nombre}.{acc} es sensible y requiere una aprobación humana previa en la ejecución")
        params = resolver(paso.get("parametros", {}), ns)
        if estado["modo"] == "prueba" and accion.riesgo != "lectura":
            resultado = {"simulado": True, "accion": f"{con_nombre}.{acc}", "parametros": params}
        else:
            try:
                resultado = accion.funcion(**params, _proyecto=self.p, _unidad=estado["unidad"])
            except ConectorError:
                raise
            except Exception as e:  # noqa: BLE001 — se registra y se corta la ejecución
                raise ConectorError(f"{con_nombre}.{acc} falló: {type(e).__name__}: {e}") from None
        estado["pasos"][paso["id"]] = resultado
        traza.evento("integracion", paso=paso["id"], accion=f"{con_nombre}.{acc}", riesgo=accion.riesgo,
                     simulado=bool(resultado.get("simulado")) if isinstance(resultado, dict) else False,
                     parametros=params)
        return "ok"

    def _p_salida(self, paso, estado, traza, ns):
        plantilla = self.p.ruta(paso["plantilla"]).read_text(encoding="utf-8")
        texto = self.jinja.from_string(plantilla).render(**ns, ejecucion={
            "id": estado["run_id"], "version": estado["version"], "inicio": estado["inicio"],
            "advertencias": estado["advertencias"]})
        out = Path(estado["_dir"]) / paso["archivo"]
        if not out.resolve().is_relative_to(Path(estado["_dir"]).resolve()):
            raise EjecucionError(f"El archivo de salida debe quedar dentro de la ejecución: {paso['archivo']}")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(texto, encoding="utf-8")
        estado["salidas"].append(str(out))
        estado["pasos"][paso["id"]] = {"archivo": str(out), "texto": texto}
        traza.evento("salida", paso=paso["id"], archivo=str(out), caracteres=len(texto))
        return "ok"


def cargar_entrada(path: str) -> dict:
    p = Path(path)
    texto = p.read_text(encoding="utf-8")
    datos = yaml.safe_load(texto) if p.suffix in (".yaml", ".yml") else json.loads(texto)
    if not isinstance(datos, dict):
        raise EjecucionError("La entrada debe ser un objeto con los campos del workflow")
    return datos
