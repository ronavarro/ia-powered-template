"""Línea de comandos: python -m aip <comando>

  validar        valida la definición completa (--estricto: los pendientes también fallan)
  ejecutar       corre el workflow con una entrada
  aprobar        registra la decisión de un paso humano y continúa
  cancelar       cancela una ejecución en espera
  estado         muestra el estado de una ejecución
  ejecuciones    lista las últimas ejecuciones
  eval           corre las evaluaciones (simulado por defecto; --real usa el modelo)
  diff           evaluaciones antes/después contra una versión de git
  nivel          nivel de autonomía del cambio actual contra una versión de git
  pausar         pausa la operación (no se aceptan ejecuciones nuevas ni reanudaciones)
  reanudar-operacion  quita la pausa
  catalogo       ficha del workflow para el catálogo DAGMA
  metricas       resumen de ejecuciones (CSV)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

import yaml

from . import definicion as defmod
from . import evals as evalmod
from . import nivel as nivelmod
from .config import Proyecto
from .motor import EjecucionError, Motor, Opciones, cargar_entrada
from .traza import Traza, ahora


def _imprimir_estado(e: dict):
    print(f"Ejecución {e['run_id']} · {e['workflow']} v{e['version']} · unidad {e['unidad']} · modo {e['modo']}")
    print(f"Estado: {e['estado'].upper()}")
    if e.get("esperando"):
        w = e["esperando"]
        print(f"Esperando decisión de: {w['rol']} (paso «{w['paso']}»)\n  {w['pregunta']}")
        print(f"  → python -m aip aprobar {e['run_id']} --decision aprobar|rechazar --por \"Nombre\"")
    for a in e.get("advertencias", []):
        print(f"  ! {a}")
    for x in e.get("errores", []):
        print(f"  ✗ {x}")
    for s in e.get("salidas", []):
        print(f"  → salida: {s}")
    print(f"Costo: USD {e.get('costo_usd', 0):.4f} · tokens {e.get('tokens_entrada', 0)}/{e.get('tokens_salida', 0)}")


def cmd_validar(p, a):
    probs = defmod.validar(p)
    errores = [x for x in probs if x.nivel == "error"]
    pendientes = [x for x in probs if x.nivel == "pendiente"]
    for x in probs:
        print(x)
    print(f"\n{len(errores)} errores · {len(pendientes)} pendientes de completar · "
          f"{len(probs) - len(errores) - len(pendientes)} advertencias")
    if errores or (a.estricto and pendientes):
        return 1
    print("Definición válida." if not pendientes else "Definición válida, con pendientes de completar.")
    return 0


def cmd_ejecutar(p, a):
    motor = Motor(p)
    respuestas = yaml.safe_load(Path(a.simulado).read_text(encoding="utf-8")) if a.simulado else {}
    op = Opciones(unidad=a.unidad, modo="prueba" if a.prueba else "real",
                  proveedor="simulado" if a.simulado else "anthropic",
                  respuestas_ia=respuestas or {}, forzar=a.forzar)
    e = motor.iniciar(cargar_entrada(a.entrada), op)
    _imprimir_estado(e)
    return 0 if e["estado"] in ("completado", "esperando_aprobacion") else 2


def cmd_aprobar(p, a):
    e = Motor(p).reanudar(a.run_id, a.decision, a.por, a.comentario or "")
    _imprimir_estado(e)
    return 0 if e["estado"] in ("completado", "esperando_aprobacion", "rechazado") else 2


def cmd_cancelar(p, a):
    e = Motor(p).cancelar(a.run_id, a.por, a.motivo)
    _imprimir_estado(e)
    return 0


def cmd_estado(p, a):
    d = p.dir_ejecuciones / a.run_id
    if not (d / "estado.json").exists():
        print(f"No existe la ejecución {a.run_id}", file=sys.stderr)
        return 1
    _imprimir_estado(Traza.leer_estado(d))
    if a.traza:
        for ev in Traza.leer_eventos(d):
            print(json.dumps(ev, ensure_ascii=False))
    return 0


def _todas(p):
    base = p.dir_ejecuciones
    out = []
    for d in sorted(base.glob("*/estado.json")) if base.exists() else []:
        try:
            out.append(json.loads(d.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return out


def cmd_ejecuciones(p, a):
    filas = _todas(p)[-a.n:]
    if not filas:
        print("Sin ejecuciones registradas.")
    for e in filas:
        print(f"{e['run_id']}  {e['estado']:22} {e['unidad']:10} v{e['version']:8} USD {e.get('costo_usd', 0):.4f}  {e['inicio']}")
    return 0


def cmd_eval(p, a):
    res = evalmod.correr(p, a.caso, a.real)
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    if not res:
        print("No hay casos en evals/casos/. Un workflow sin evaluaciones no se puede publicar.")
        return 1
    print(evalmod.tabla(res))
    return 0 if all(r["ok"] for r in res) else 1


def cmd_diff(p, a):
    rep = evalmod.comparar(p, a.base, a.real)
    if a.salida:
        Path(a.salida).write_text(rep, encoding="utf-8")
    print(rep)
    return 0


def cmd_nivel(p, a):
    items = nivelmod.clasificar(p, a.base)
    n = nivelmod.nivel_maximo(items)
    req = nivelmod.requisitos(p, a.base, items)
    if a.json:
        print(json.dumps({"nivel": n, "descripcion": nivelmod.DESCRIPCION.get(n, "sin cambios"),
                          "items": [i.__dict__ for i in items], "requisitos": req}, ensure_ascii=False, indent=1))
        return 0
    print(f"Nivel del cambio: {n} — {nivelmod.DESCRIPCION.get(n, 'sin cambios')}\n")
    for i in items:
        print(f"  N{i.nivel}  {i.archivo}  ({i.motivo})")
    print("\nRequisitos para publicar:")
    for r in req:
        print(f"  - {r}")
    return 0


def cmd_pausar(p, a):
    p.archivo_pausa.parent.mkdir(parents=True, exist_ok=True)
    p.archivo_pausa.write_text(f"Pausado por {a.por} el {ahora()}: {a.motivo}\n", encoding="utf-8")
    print(f"Workflow PAUSADO. Archivo: {p.archivo_pausa}")
    return 0


def cmd_reanudar_operacion(p, a):
    if p.archivo_pausa.exists():
        p.archivo_pausa.unlink()
    print(f"Pausa levantada por {a.por}. Recordá registrar la validación de negocio en docs/operacion/incidentes.md.")
    return 0


def cmd_catalogo(p, a):
    d = defmod.cargar(p)
    ficha = dict(d.catalogo or {})
    ficha["version_activa"] = d.version
    ficha["nombre"] = d.workflow.get("nombre")
    ficha["pasos"] = [f"{x['id']} ({x['tipo']})" for x in d.workflow["pasos"]]
    ficha["permisos"] = [f"{x['conector']}: {', '.join(x['acciones'])}" for x in d.workflow.get("permisos", [])]
    if a.formato == "json":
        print(json.dumps(ficha, ensure_ascii=False, indent=1))
    else:
        print(yaml.safe_dump(ficha, allow_unicode=True, sort_keys=False))
    return 0


def cmd_metricas(p, a):
    filas = [e for e in _todas(p) if e.get("modo") == "real" and (not a.desde or e["inicio"] >= a.desde)]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["run_id", "unidad", "version", "estado", "inicio", "fin", "costo_usd", "tokens_entrada",
                "tokens_salida", "pasos_ia", "aprobaciones", "rechazos", "advertencias", "errores"])
    for e in filas:
        w.writerow([e["run_id"], e["unidad"], e["version"], e["estado"], e["inicio"], e.get("fin") or "",
                    e.get("costo_usd", 0), e.get("tokens_entrada", 0), e.get("tokens_salida", 0), e.get("pasos_ia", 0),
                    sum(1 for x in e.get("aprobaciones", []) if x["decision"] == "aprobar"),
                    sum(1 for x in e.get("aprobaciones", []) if x["decision"] == "rechazar"),
                    len(e.get("advertencias", [])), len(e.get("errores", []))])
    print(buf.getvalue(), end="")
    return 0


def construir_parser():
    ap = argparse.ArgumentParser(prog="python -m aip", description="Runtime de workflows del Motor 2 - Dagma AI Powered")
    ap.add_argument("--raiz", help="raíz del repo del workflow (por defecto, se detecta)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("validar"); s.add_argument("--estricto", action="store_true"); s.set_defaults(f=cmd_validar)
    s = sub.add_parser("ejecutar")
    s.add_argument("--entrada", required=True, help="archivo JSON o YAML con los campos de entrada")
    s.add_argument("--unidad", required=True)
    s.add_argument("--prueba", action="store_true", help="simula acciones de escritura")
    s.add_argument("--simulado", help="YAML con respuestas de IA por paso (sin modelo real)")
    s.add_argument("--forzar", action="store_true", help="permite repetir una entrada ya procesada")
    s.set_defaults(f=cmd_ejecutar)
    s = sub.add_parser("aprobar"); s.add_argument("run_id"); s.add_argument("--decision", required=True, choices=["aprobar", "rechazar"])
    s.add_argument("--por", required=True); s.add_argument("--comentario"); s.set_defaults(f=cmd_aprobar)
    s = sub.add_parser("cancelar"); s.add_argument("run_id"); s.add_argument("--por", required=True)
    s.add_argument("--motivo", required=True); s.set_defaults(f=cmd_cancelar)
    s = sub.add_parser("estado"); s.add_argument("run_id"); s.add_argument("--traza", action="store_true"); s.set_defaults(f=cmd_estado)
    s = sub.add_parser("ejecuciones"); s.add_argument("--n", type=int, default=20); s.set_defaults(f=cmd_ejecuciones)
    s = sub.add_parser("eval"); s.add_argument("--caso"); s.add_argument("--real", action="store_true")
    s.add_argument("--json"); s.set_defaults(f=cmd_eval)
    s = sub.add_parser("diff"); s.add_argument("--base", default="origin/main"); s.add_argument("--real", action="store_true")
    s.add_argument("--salida"); s.set_defaults(f=cmd_diff)
    s = sub.add_parser("nivel"); s.add_argument("--base", default="origin/main"); s.add_argument("--json", action="store_true")
    s.set_defaults(f=cmd_nivel)
    s = sub.add_parser("pausar"); s.add_argument("--motivo", required=True); s.add_argument("--por", required=True); s.set_defaults(f=cmd_pausar)
    s = sub.add_parser("reanudar-operacion"); s.add_argument("--por", required=True); s.set_defaults(f=cmd_reanudar_operacion)
    s = sub.add_parser("catalogo"); s.add_argument("--formato", choices=["yaml", "json"], default="yaml"); s.set_defaults(f=cmd_catalogo)
    s = sub.add_parser("metricas"); s.add_argument("--desde"); s.set_defaults(f=cmd_metricas)
    return ap


def main(argv=None) -> int:
    a = construir_parser().parse_args(argv)
    p = Proyecto.cargar(a.raiz)
    try:
        return a.f(p, a)
    except (EjecucionError, FileNotFoundError, RuntimeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
