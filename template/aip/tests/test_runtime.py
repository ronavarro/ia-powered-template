"""Pruebas del runtime aip sobre un proyecto de prueba genérico (fixtures/proyecto)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from aip import definicion, evals, nivel
from aip.config import Proyecto, parse_shell_config
from aip.expr import ExprError, evaluar, validar_sintaxis
from aip.motor import Duplicado, EjecucionError, Motor, Opciones, Pausado

FIXTURE = Path(__file__).parent / "fixtures" / "proyecto"
IA_OK = {"clasificar": {"prioridad": "media", "resumen": "Resumen de prueba"}}


@pytest.fixture
def proyecto(tmp_path):
    destino = tmp_path / "proyecto"
    shutil.copytree(FIXTURE, destino)
    return Proyecto.cargar(destino)


def op(**kw):
    base = dict(unidad="norte", modo="real", proveedor="simulado", respuestas_ia=IA_OK)
    base.update(kw)
    return Opciones(**base)


# ------------------------------------------------------------------ expresiones
class TestExpresiones:
    datos = {"entrada": {"monto": 1500, "texto": "Hay RIESGO alto", "nada": None}, "reglas": {"umbral": 1000}}

    def test_comparaciones_y_logica(self):
        assert evaluar("entrada.monto >= reglas.umbral and not vacio(entrada.texto)", self.datos)
        assert evaluar("entrada.nada > 5", self.datos) is False  # None no rompe la comparación

    def test_funciones_seguras(self):
        assert evaluar("contiene(entrada.texto, 'riesgo')", self.datos)
        assert evaluar("redondear(entrada.monto / 7, 2)", self.datos) == 214.29

    @pytest.mark.parametrize("ex", [
        "__import__('os').system('x')", "entrada.__class__", "open('x')", "[x for x in entrada]",
        "lambda: 1", "entrada.texto.upper()",
    ])
    def test_bloquea_construcciones_peligrosas(self, ex):
        assert validar_sintaxis(ex) is not None
        with pytest.raises(ExprError):
            evaluar(ex, self.datos)

    def test_nombre_desconocido_explica(self):
        with pytest.raises(ExprError, match="Disponibles"):
            evaluar("enrtada.monto > 1", self.datos)

    def test_division_por_cero(self):
        with pytest.raises(ExprError, match="División por cero"):
            evaluar("entrada.monto / 0", self.datos)


def test_parse_config():
    cfg = parse_shell_config('A="uno"\nB=\'^(x|y)/\'\n# comentario\nC=tres # nota\n')
    assert cfg == {"A": "uno", "B": "^(x|y)/", "C": "tres"}


# ------------------------------------------------------------------- validación
def test_fixture_valida(proyecto):
    probs = definicion.validar(proyecto)
    assert [p for p in probs if p.nivel == "error"] == []


def test_validacion_detecta_errores(proyecto):
    wf = yaml.safe_load(proyecto.ruta("workflow", "workflow.yaml").read_text())
    wf["pasos"][0]["calculos"]["malo"] = "__import__('os')"
    wf["pasos"].append({"id": "extra", "tipo": "integracion", "conector": "mail", "accion": "enviar"})
    proyecto.ruta("workflow", "workflow.yaml").write_text(yaml.safe_dump(wf, allow_unicode=True))
    reg = yaml.safe_load(proyecto.ruta("reglas", "base.yaml").read_text())
    reg["umbral_aprobacion"]["valor"] = 99999  # fuera de rango
    proyecto.ruta("reglas", "base.yaml").write_text(yaml.safe_dump(reg))
    msgs = " | ".join(str(p) for p in definicion.validar(proyecto) if p.nivel == "error")
    assert "expresión inválida" in msgs
    assert "no está en «permisos»" in msgs
    assert "fuera del rango" in msgs


def test_validacion_marca_pendientes(proyecto):
    proyecto.ruta("contexto", "workflow", "definiciones.md").write_text("<!-- COMPLETAR: glosario -->")
    assert any(p.nivel == "pendiente" for p in definicion.validar(proyecto))


# ------------------------------------------------------------------- ejecución
def test_ejecucion_completa_con_traza(proyecto):
    e = Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 500, "categoria": "compra"}, op())
    assert e["estado"] == "completado"
    assert e["omitidos"] == ["aprobacion"]
    assert e["calc"] == {"requiere_aprobacion": False, "monto_con_iva": 605.0}
    assert "Conviene agregar un detalle" in e["advertencias"]
    informe = Path(e["salidas"][0]).read_text()
    assert "Resumen de prueba" in informe and "$ 605,00" in informe
    eventos = [json.loads(l)["evento"] for l in (proyecto.dir_ejecuciones / e["run_id"] / "traza.jsonl").read_text().splitlines()]
    assert eventos[0] == "inicio" and eventos[-1] == "fin" and "ia_llamada" in eventos and "integracion" in eventos
    ia = [json.loads(l) for l in (proyecto.dir_ejecuciones / e["run_id"] / "traza.jsonl").read_text().splitlines()
          if json.loads(l)["evento"] == "ia_llamada"][0]
    assert "contexto/unidades/norte/objetivos.md" in ia["contexto_fuentes"] and ia["contexto_hash"]


def test_reglas_por_unidad(proyecto):
    d = definicion.cargar(proyecto)
    assert d.reglas_para("norte")["umbral_aprobacion"] == 1000
    assert d.reglas_para("sur")["umbral_aprobacion"] == 2000


def test_validacion_de_entrada(proyecto):
    e = Motor(proyecto).iniciar({"solicitante": "", "monto": "abc", "categoria": "otra", "extra": 1}, op())
    assert e["estado"] == "error_validacion"
    txt = " ".join(e["errores"])
    assert "solicitante" in txt and "numero" in txt and "categoria" in txt and "extra" in txt


def test_regla_de_negocio_corta(proyecto):
    e = Motor(proyecto).iniciar({"solicitante": "X", "monto": 200000, "categoria": "compra"}, op())
    assert e["estado"] == "error_validacion" and "máximo" in e["errores"][0]


def test_aprobacion_humana_espera_y_reanuda(proyecto):
    m = Motor(proyecto)
    e = m.iniciar({"solicitante": "Beto", "monto": 3000, "categoria": "servicio", "detalle": "x"}, op())
    assert e["estado"] == "esperando_aprobacion"
    assert "Beto" in e["esperando"]["pregunta"] and "$ 3.000,00" in e["esperando"]["pregunta"]
    with pytest.raises(EjecucionError, match="quién decide"):
        m.reanudar(e["run_id"], "aprobar", " ")
    e2 = Motor(proyecto).reanudar(e["run_id"], "aprobar", "Owner Prueba", "ok")
    assert e2["estado"] == "completado"
    assert e2["aprobaciones"][0]["por"] == "Owner Prueba"


def test_rechazo_termina(proyecto):
    m = Motor(proyecto)
    e = m.iniciar({"solicitante": "Beto", "monto": 3000, "categoria": "servicio"}, op())
    e2 = m.reanudar(e["run_id"], "rechazar", "Owner")
    assert e2["estado"] == "rechazado"


def test_no_reanuda_con_otra_version(proyecto):
    m = Motor(proyecto)
    e = m.iniciar({"solicitante": "Beto", "monto": 3000, "categoria": "servicio"}, op())
    proyecto.ruta("VERSION").write_text("1.1.0\n")
    with pytest.raises(EjecucionError, match="versión"):
        Motor(proyecto).reanudar(e["run_id"], "aprobar", "Owner")


def test_duplicados(proyecto):
    m = Motor(proyecto)
    entrada = {"solicitante": "Ana", "monto": 500, "categoria": "compra"}
    m.iniciar(entrada, op())
    with pytest.raises(Duplicado):
        m.iniciar(entrada, op())
    assert m.iniciar(entrada, op(forzar=True))["estado"] == "completado"
    assert m.iniciar(entrada, op(modo="prueba"))["estado"] == "completado"  # pruebas no reservan clave


def test_entrada_invalida_no_reserva_clave(proyecto):
    m = Motor(proyecto)
    m.iniciar({"solicitante": "Ana", "monto": -1, "categoria": "compra"}, op())
    m.iniciar({"solicitante": "Ana", "monto": -1, "categoria": "compra"}, op())  # no levanta Duplicado


def test_pausa(proyecto):
    proyecto.archivo_pausa.parent.mkdir(parents=True, exist_ok=True)
    proyecto.archivo_pausa.write_text("Incidente 12")
    with pytest.raises(Pausado, match="Incidente 12"):
        Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op())
    # las evaluaciones (modo prueba) siguen funcionando durante la pausa
    assert Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op(modo="prueba"))["estado"] == "completado"


def test_conexion_no_habilitada_en_la_unidad(proyecto):
    e = Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op(unidad="sur"))
    assert e["estado"] == "error" and "no tiene habilitada" in e["errores"][0]


def test_modo_prueba_simula_escrituras(proyecto, registro):
    e = Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op(modo="prueba"))
    assert e["pasos"]["registrar"]["simulado"] is True
    assert registro.LLAMADAS == []


def test_modo_real_ejecuta_escrituras(proyecto, registro):
    Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op())
    assert registro.LLAMADAS == [("Ana", "media", "norte")]


def test_accion_sensible_exige_aprobacion(proyecto):
    wf = yaml.safe_load(proyecto.ruta("workflow", "workflow.yaml").read_text())
    wf["pasos"].insert(1, {"id": "limpiar", "tipo": "integracion", "conector": "registro", "accion": "borrar_todo"})
    proyecto.ruta("workflow", "workflow.yaml").write_text(yaml.safe_dump(wf, allow_unicode=True))
    e = Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op())
    assert e["estado"] == "error" and "sensible" in e["errores"][0]


def test_salida_ia_invalida_reintenta_y_falla(proyecto):
    e = Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"},
                                op(respuestas_ia={"clasificar": {"prioridad": "urgentísima", "resumen": "x"}}))
    assert e["estado"] == "error" and "esquema" in e["errores"][0]
    eventos = (proyecto.dir_ejecuciones / e["run_id"] / "traza.jsonl").read_text()
    assert eventos.count('"ia_salida_invalida"') == 2  # intento original + 1 reintento


def test_limite_de_pasos_ia(proyecto):
    wf = yaml.safe_load(proyecto.ruta("workflow", "workflow.yaml").read_text())
    wf["limites"]["pasos_ia_max"] = 0
    proyecto.ruta("workflow", "workflow.yaml").write_text(yaml.safe_dump(wf, allow_unicode=True))
    e = Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op())
    assert e["estado"] == "error" and "máximo de pasos de IA" in e["errores"][0]


def test_salida_no_escapa_del_directorio(proyecto):
    wf = yaml.safe_load(proyecto.ruta("workflow", "workflow.yaml").read_text())
    wf["pasos"][-1]["archivo"] = "../../fuera.md"
    proyecto.ruta("workflow", "workflow.yaml").write_text(yaml.safe_dump(wf, allow_unicode=True))
    e = Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op())
    assert e["estado"] == "error" and "dentro de la ejecución" in e["errores"][0]


def test_plantilla_sandbox(proyecto):
    proyecto.ruta("plantillas", "informe.md.j2").write_text("{{ ''.__class__.__mro__ }}")
    e = Motor(proyecto).iniciar({"solicitante": "Ana", "monto": 5, "categoria": "compra"}, op())
    assert e["estado"] == "error"


# ---------------------------------------------------------------- evaluaciones
def test_evaluaciones_del_fixture(proyecto):
    res = evals.correr(proyecto)
    assert [r["caso"] for r in res] == ["01-completa-bajo-umbral", "02-requiere-aprobacion", "03-monto-invalido"]
    assert all(r["ok"] for r in res), [r["fallas"] for r in res]


def test_evaluacion_detecta_regresion(proyecto):
    reg = yaml.safe_load(proyecto.ruta("reglas", "base.yaml").read_text())
    reg["umbral_aprobacion"]["valor"] = 500  # el caso 01 ahora requeriría aprobación
    proyecto.ruta("reglas", "base.yaml").write_text(yaml.safe_dump(reg))
    res = {r["caso"]: r for r in evals.correr(proyecto)}
    assert not res["01-completa-bajo-umbral"]["ok"]


# ------------------------------------------------- git: nivel y antes/después
def _git(raiz, *args):
    subprocess.run(["git", "-C", str(raiz), *args], check=True, capture_output=True)


@pytest.fixture
def repo(proyecto):
    # Como en un repo real, el runtime viaja dentro del repo del workflow.
    shutil.copytree(Path(__file__).parents[1], proyecto.raiz / "aip",
                    ignore=shutil.ignore_patterns("tests", "__pycache__"))
    _git(proyecto.raiz, "init", "-q", "-b", "main")
    _git(proyecto.raiz, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    _git(proyecto.raiz, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
    return proyecto


def _set_regla(p, archivo, nombre, valor):
    f = p.ruta("reglas", archivo)
    d = yaml.safe_load(f.read_text())
    d[nombre]["valor"] = valor
    f.write_text(yaml.safe_dump(d))


def test_nivel_1_contexto_y_regla_en_rango(repo):
    repo.ruta("contexto", "unidades", "norte", "objetivos.md").write_text("Nuevo objetivo comercial.")
    _set_regla(repo, "base.yaml", "umbral_aprobacion", 1500)
    (repo.ruta("evals", "casos") / "04-nuevo.yaml").write_text("nombre: x\nentrada: {}\n")
    items = nivel.clasificar(repo, "HEAD")
    assert nivel.nivel_maximo(items) == 1, [i.__dict__ for i in items]


def test_nivel_2_regla_fuera_de_rango_o_del_owner(repo):
    _set_regla(repo, "base.yaml", "umbral_aprobacion", 9000)
    assert nivel.nivel_maximo(nivel.clasificar(repo, "HEAD")) == 2
    _git(repo.raiz, "checkout", "--", ".")
    _set_regla(repo, "base.yaml", "monto_maximo", 5)
    items = nivel.clasificar(repo, "HEAD")
    assert nivel.nivel_maximo(items) == 2 and "owner" in items[0].motivo


def test_nivel_2_modificar_caso_existente(repo):
    f = repo.ruta("evals", "casos", "03-monto-invalido.yaml")
    f.write_text(f.read_text().replace("positivo", "algo"))
    assert nivel.nivel_maximo(nivel.clasificar(repo, "HEAD")) == 2


def test_nivel_3_permisos_y_protegidos(repo):
    wf = repo.ruta("workflow", "workflow.yaml")
    wf.write_text(wf.read_text().replace("acciones: [agregar, borrar_todo]", "acciones: [agregar]"))
    assert nivel.nivel_maximo(nivel.clasificar(repo, "HEAD")) == 3
    _git(repo.raiz, "checkout", "--", ".")
    repo.ruta("contexto", "holding", "politicas.md").write_text("otra política")
    items = nivel.clasificar(repo, "HEAD")
    assert nivel.nivel_maximo(items) == 3 and "protegida" in items[0].motivo


def test_requisitos_piden_version(repo):
    _set_regla(repo, "base.yaml", "monto_maximo", 5)
    req = " ".join(nivel.requisitos(repo, "HEAD", nivel.clasificar(repo, "HEAD")))
    assert "Subir la versión" in req and "owner" in req


def test_antes_despues(repo):
    _set_regla(repo, "base.yaml", "umbral_aprobacion", 500)
    rep = evals.comparar(repo, "HEAD")
    assert "3/3 → 2/3" in rep
    assert "Casos que pasaban y ahora fallan" in rep and "01-completa-bajo-umbral" in rep


def test_cli_validar_y_eval(proyecto):
    env_py = [sys.executable, "-m", "aip", "--raiz", str(proyecto.raiz)]
    r = subprocess.run(env_py + ["validar"], capture_output=True, text=True, cwd=Path(__file__).parents[2])
    assert r.returncode == 0, r.stdout + r.stderr
    r = subprocess.run(env_py + ["eval"], capture_output=True, text=True, cwd=Path(__file__).parents[2])
    assert r.returncode == 0 and "3/3 casos OK" in r.stdout
