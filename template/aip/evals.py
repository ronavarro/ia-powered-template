"""Evaluaciones: casos reales y de fallo con resultado esperado, y comparación antes/después.

Un caso (evals/casos/*.yaml):

    nombre: Solicitud completa sobre el umbral
    unidad: hip
    entrada: {...}
    respuestas_ia:          # modo simulado: qué devuelve cada paso de IA
      analizar: {...}
    aprobaciones:           # decisiones simuladas de pasos humanos
      aprobacion_owner: aprobar
    esperado:
      estado: completado
      checks:               # expresiones que deben ser verdaderas
        - calc.requiere_aprobacion == True
      pasos_omitidos: [notificar]
      errores_contienen: ["monto"]
      salida_contiene: {reporte: ["Resumen"]}
      rubrica:              # solo con --real: un modelo juez evalúa la salida de IA
        - El resumen menciona el riesgo principal

Las evaluaciones corren en modo prueba: las acciones de escritura se simulan.
"""
from __future__ import annotations

import difflib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from . import llm as llmmod
from .config import Proyecto
from .expr import ExprError, evaluar
from .motor import Motor, Opciones, EjecucionError


def cargar_casos(p: Proyecto, filtro: str | None = None) -> list[tuple[Path, dict]]:
    base = p.ruta("evals", "casos")
    patron = f"*{filtro}*.yaml" if filtro else "*.yaml"
    casos = []
    for f in sorted(base.glob(patron)) if base.exists() else []:
        datos = yaml.safe_load(f.read_text(encoding="utf-8"))
        if isinstance(datos, dict) and "entrada" in datos:
            casos.append((f, datos))
    return casos


def correr_caso(motor: Motor, archivo: Path, caso: dict, real: bool, tmp: Path) -> dict:
    esperado = caso.get("esperado", {}) or {}
    res = {"caso": archivo.stem, "nombre": caso.get("nombre", archivo.stem), "ok": True,
           "fallas": [], "estado": None, "rubrica": [], "costo_usd": 0.0}
    op = Opciones(unidad=caso.get("unidad") or next(iter(motor.d.unidades), ""), modo="prueba",
                  proveedor="anthropic" if real else "simulado",
                  respuestas_ia=caso.get("respuestas_ia") or {}, aprobaciones=caso.get("aprobaciones") or {},
                  dir_ejecuciones=tmp, run_id=archivo.stem)
    try:
        est = motor.iniciar(caso.get("entrada") or {}, op)
    except EjecucionError as e:
        res.update(ok=False, fallas=[f"No se pudo ejecutar: {e}"])
        return res
    res["estado"] = est["estado"]
    res["costo_usd"] = est["costo_usd"]
    res["resultado"] = {"calc": est["calc"], "pasos": {k: v for k, v in est["pasos"].items()},
                        "omitidos": est["omitidos"], "errores": est["errores"], "advertencias": est["advertencias"]}

    def falla(msg):
        res["ok"] = False
        res["fallas"].append(msg)

    if "estado" in esperado and est["estado"] != esperado["estado"]:
        falla(f"estado esperado «{esperado['estado']}», obtenido «{est['estado']}» {est['errores'][:2]}")
    ns = {"entrada": est["entrada"], "calc": est["calc"], "pasos": est["pasos"],
          "reglas": motor.d.reglas_para(est["unidad"]), "estado": est["estado"],
          "errores": est["errores"], "advertencias": est["advertencias"],
          "unidad": {"id": est["unidad"]}}
    for chk in esperado.get("checks", []) or []:
        ex = chk["expr"] if isinstance(chk, dict) else chk
        try:
            if not evaluar(ex, ns):
                falla(f"check falso: {ex}")
        except ExprError as e:
            falla(f"check inválido «{ex}»: {e}")
    for pid in esperado.get("pasos_omitidos", []) or []:
        if pid not in est["omitidos"]:
            falla(f"se esperaba omitir el paso «{pid}»")
    for pid in esperado.get("pasos_ejecutados", []) or []:
        if pid not in est["ejecutados"]:
            falla(f"se esperaba ejecutar el paso «{pid}»")
    for txt in esperado.get("errores_contienen", []) or []:
        if not any(txt.lower() in e.lower() for e in est["errores"]):
            falla(f"ningún error contiene «{txt}»")
    for pid, textos in (esperado.get("salida_contiene") or {}).items():
        contenido = (est["pasos"].get(pid) or {}).get("texto", "")
        for txt in textos:
            if txt not in contenido:
                falla(f"la salida «{pid}» no contiene «{txt}»")

    rubrica = esperado.get("rubrica") or []
    if rubrica and real and est["estado"] == "completado":
        juez = llmmod.crear("anthropic", motor.p.cfg)
        salida_ia = {k: v for k, v in est["pasos"].items() if k in _pasos_ia(motor)}
        for criterio in rubrica:
            r = juez.completar("juez",
                               "Sos un evaluador estricto. Respondé solo JSON: {\"cumple\": bool, \"motivo\": string}.",
                               f"Criterio: {criterio}\n\nSalida a evaluar:\n{json.dumps(salida_ia, ensure_ascii=False)}", 300)
            try:
                v = llmmod.extraer_json(r.texto)
            except llmmod.LLMError as e:
                v = {"cumple": False, "motivo": str(e)}
            res["rubrica"].append({"criterio": criterio, **v})
            if not v.get("cumple"):
                falla(f"rúbrica no cumplida: {criterio} — {v.get('motivo')}")
    elif rubrica:
        res["rubrica"] = [{"criterio": c, "cumple": None, "motivo": "no evaluado (modo simulado)"} for c in rubrica]
    return res


def _pasos_ia(motor: Motor) -> set:
    return {p["id"] for p in motor.d.workflow["pasos"] if p["tipo"] == "ia"}


def correr(p: Proyecto, filtro: str | None = None, real: bool = False) -> list[dict]:
    motor = Motor(p)
    with tempfile.TemporaryDirectory(prefix="aip-eval-") as tmp:
        return [correr_caso(motor, f, c, real, Path(tmp)) for f, c in cargar_casos(p, filtro)]


def tabla(resultados: list[dict]) -> str:
    lineas = [f"{'CASO':40} {'ESTADO':20} RESULTADO"]
    for r in resultados:
        marca = "OK" if r["ok"] else "FALLA"
        lineas.append(f"{r['caso'][:40]:40} {str(r['estado'])[:20]:20} {marca}")
        for f in r["fallas"]:
            lineas.append(f"    - {f}")
        for rb in r.get("rubrica", []):
            if rb.get("cumple") is None:
                lineas.append(f"    · rúbrica sin evaluar: {rb['criterio']}")
    ok = sum(r["ok"] for r in resultados)
    lineas.append(f"\n{ok}/{len(resultados)} casos OK")
    return "\n".join(lineas)


# ------------------------------------------------------------- antes / después
def comparar(p: Proyecto, base: str, real: bool = False) -> str:
    """Corre las evaluaciones en la versión `base` (git) y en la actual; devuelve un reporte Markdown."""
    despues = correr(p, real=real)
    antes, nota = _correr_en_ref(p.raiz, base, real)
    return reporte_comparacion(antes, despues, base, nota)


def _correr_en_ref(raiz: Path, ref: str, real: bool):
    with tempfile.TemporaryDirectory(prefix="aip-base-") as tmp:
        wt = Path(tmp) / "base"
        r = subprocess.run(["git", "-C", str(raiz), "worktree", "add", "--detach", str(wt), ref],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return [], f"No se pudo preparar la versión base «{ref}»: {r.stderr.strip()[:200]}"
        try:
            out = Path(tmp) / "antes.json"
            env = {k: v for k, v in os.environ.items() if k != "AIP_RAIZ"}
            cmd = [sys.executable, "-m", "aip", "eval", "--json", str(out)] + (["--real"] if real else [])
            subprocess.run(cmd, cwd=wt, capture_output=True, text=True, env=env, timeout=900)
            if not out.exists():
                return [], f"La versión base «{ref}» no pudo evaluarse (¿sin evaluaciones o definición inválida?)"
            return json.loads(out.read_text(encoding="utf-8")), ""
        finally:
            subprocess.run(["git", "-C", str(raiz), "worktree", "remove", "--force", str(wt)], capture_output=True)


def _aplanar(x, prefijo=""):
    out = {}
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "texto":
                continue
            out.update(_aplanar(v, f"{prefijo}.{k}" if prefijo else k))
    elif isinstance(x, list) and x and all(isinstance(i, dict) for i in x):
        for i, v in enumerate(x):
            out.update(_aplanar(v, f"{prefijo}[{i}]"))
    else:
        out[prefijo] = x
    return out


def reporte_comparacion(antes: list[dict], despues: list[dict], base: str, nota: str = "") -> str:
    a = {r["caso"]: r for r in antes}
    d = {r["caso"]: r for r in despues}
    ok_a, ok_d = sum(r["ok"] for r in antes), sum(r["ok"] for r in despues)
    lin = ["## Evaluación antes / después", "",
           f"Base: `{base}` · Casos OK: **{ok_a}/{len(antes)} → {ok_d}/{len(despues)}**", ""]
    if nota:
        lin += [f"> {nota}", ""]
    empeoran = [c for c in d if c in a and a[c]["ok"] and not d[c]["ok"]]
    if empeoran:
        lin += [f"⚠️ **Casos que pasaban y ahora fallan:** {', '.join(empeoran)}", ""]
    lin += ["| Caso | Antes | Después | Cambios en el resultado |", "|---|---|---|---|"]
    for caso in sorted(set(a) | set(d)):
        ra, rd = a.get(caso), d.get(caso)
        ea = "—" if not ra else f"{'✅' if ra['ok'] else '❌'} {ra['estado']}"
        ed = "—" if not rd else f"{'✅' if rd['ok'] else '❌'} {rd['estado']}"
        cambios = []
        if ra and rd:
            fa = _aplanar((ra.get("resultado") or {}))
            fd = _aplanar((rd.get("resultado") or {}))
            for k in sorted(set(fa) | set(fd)):
                if fa.get(k) != fd.get(k):
                    cambios.append(f"`{k}`: {_corto(fa.get(k))} → {_corto(fd.get(k))}")
        lin.append(f"| {caso} | {ea} | {ed} | {'<br>'.join(cambios[:8]) or 'sin cambios'}"
                   f"{' (+' + str(len(cambios) - 8) + ')' if len(cambios) > 8 else ''} |")
    # Diferencias de texto en salidas
    for caso in sorted(set(a) & set(d)):
        pa = (a[caso].get("resultado") or {}).get("pasos", {})
        pd = (d[caso].get("resultado") or {}).get("pasos", {})
        for pid in sorted(set(pa) | set(pd)):
            ta = (pa.get(pid) or {}).get("texto") if isinstance(pa.get(pid), dict) else None
            td = (pd.get(pid) or {}).get("texto") if isinstance(pd.get(pid), dict) else None
            if ta != td and (ta or td):
                diff = list(difflib.unified_diff((ta or "").splitlines(), (td or "").splitlines(),
                                                 "antes", "después", lineterm="", n=1))
                lin += ["", f"<details><summary>{caso} · salida «{pid}»</summary>", "", "```diff",
                        *diff[:60], "```", "</details>"]
    return "\n".join(lin)


def _corto(v):
    s = json.dumps(v, ensure_ascii=False, default=str) if not isinstance(v, str) else v
    return (s[:60] + "…") if len(s) > 60 else s
