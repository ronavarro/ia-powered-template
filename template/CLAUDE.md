# CLAUDE.md — {{WORKFLOW_ID}} · {{WORKFLOW_NOMBRE}}

> Workflow del **Motor 2 - Dagma AI Powered** de DAGMA, creado con `dagma-aipowered-template`
> v{{TEMPLATE_VERSION}} (ver `.aip-version`). Área: {{AREA}}.

## WHY — Para qué existe

<!-- COMPLETAR con /relevar: qué resultado produce, para quién, qué problema reemplaza y cómo se
     hacía antes (proceso manual). 3 a 6 líneas, lenguaje de negocio. -->

| Rol | Persona |
|---|---|
| Owner de negocio (acepta resultados, responde por uso e impacto) | {{OWNER}} |
| Referente del área (contexto, pruebas, cambios habilitados) | {{REFERENTE}} |
| Mantenedor técnico (base, integraciones, versiones, recuperación) | {{MANTENEDOR}} |

## Quién está hablando: dos modos de trabajo

Cada sesión tiene un rol, fijado en `.claude/settings.local.json` (`"env": {"AIP_ROL": "..."}`).
Para saberlo: `echo $AIP_ROL` (vacío = `referente`, el más restrictivo).

| Rol | Quién | Qué puede cambiar | Cómo trabaja |
|---|---|---|---|
| `referente` | Persona del área, sin perfil técnico | Nivel 1: contexto (`contexto/workflow`, `contexto/unidades`), plantillas, casos de evaluación nuevos y reglas dentro de su rango | Con **`/cambio`**: Claude aclara, propone, prueba y muestra el antes/después |
| `constructor` | Mantenedor técnico / equipo de Automatización e IA | Todo salvo rutas protegidas | Con **`/construir <CLAVE-NN>`**: rol `arquitecto`, delega en subagentes |

Con el referente: **hablá en lenguaje de negocio**, sin jerga técnica. No le pidas que use git,
YAML ni la terminal: eso lo hacés vos, mostrándole qué cambia y qué resultado produce.

## WHAT — Cómo está armado

```
workflow/workflow.yaml   # pasos, conexiones, permisos, límites             (nivel 3)
reglas/                  # umbrales y parámetros; base + override por unidad  (nivel 2*)
prompts/                 # instrucciones de los pasos de IA                   (nivel 2)
plantillas/              # estructura y redacción de las salidas              (nivel 1)
contexto/holding/        # políticas DAGMA (protegido: viene de la base)
contexto/workflow/       # objetivo, glosario, criterios de calidad           (nivel 1)
contexto/unidades/<u>/   # objetivos y particularidades de cada unidad        (nivel 1)
unidades/<u>.yaml        # unidades y conexiones habilitadas                  (nivel 3)
integraciones/           # conectores a sistemas                              (nivel 3)
evals/casos/             # casos reales y de fallo con resultado esperado     (nuevos: nivel 1; existentes: nivel 2)
catalogo.yaml            # ficha del workflow en el catálogo DAGMA            (nivel 3)
aip/                     # runtime (protegido: viene de la base)
docs/                    # proceso relevado, operación, decisiones, piloto
```
\* Mover el valor de una regla dentro del rango que el owner habilitó al referente es nivel 1.

**Principio de diseño:** los números salen de pasos `regla` (verificables); la IA interpreta y
propone sobre esa evidencia; las decisiones con efecto las toma una persona (paso `humano`).

Proceso relevado: [`docs/proceso/`](docs/proceso/) · Definición: [`docs/definicion.md`](docs/definicion.md)

## HOW — Comandos

```bash
pip install -r requirements.txt
python -m aip validar                 # definición completa (CI: --estricto)
python -m aip eval                    # evaluaciones con IA simulada (rápido, sin costo)
python -m aip eval --real             # con el modelo configurado (tiene costo)
python -m aip diff --base origin/main # antes/después del cambio actual
python -m aip nivel --base origin/main# nivel de autonomía del cambio y qué aprobación necesita
python -m aip ejecutar --entrada x.json --unidad <u> --prueba   # ensayo: escrituras simuladas
python -m aip catalogo                # ficha del workflow
python -m pytest                      # pruebas del runtime y de integraciones
```

Las ejecuciones **reales**, las **aprobaciones** de pasos humanos y **levantar una pausa** las
hace una persona (los hooks lo impiden a los agentes). Operación: [`docs/operacion/runbook.md`](docs/operacion/runbook.md).

## Reglas

- **Niveles de autonomía** ([`docs/autonomia.md`](docs/autonomia.md)): todo cambio se clasifica con
  `python -m aip nivel` y sigue la aprobación de su nivel. Si un cambio de contexto modifica una
  definición o un cálculo vigente, es un cambio de **regla** (nivel 2), aunque toque un `.md`.
- **Sin evaluaciones no se publica.** Ningún caso existente se borra ni se afloja sin aprobación
  del owner.
- **Sin secretos ni datos privados en el repo.** Credenciales en el entorno del host; documentos
  confidenciales en su repositorio autorizado; casos de evaluación anonimizados.
- **Toda versión publicada es identificable**: subir el archivo `VERSION` en cada cambio (PATCH
  nivel 1, MINOR nivel 2, MAJOR si cambia la entrada o la salida). La traza de cada ejecución
  registra versión y commit.
- Ramas `<prefijo>/{{TICKET_KEY}}-NN-descripcion` (`cambio/` para pedidos del referente). Nunca se
  commitea en `main`; se publica por PR. **El merge lo hace una persona.**

## Ruteo de pedidos

| Pedido | Cómo se atiende |
|---|---|
| Relevar o redefinir el proceso | [`/relevar`](.claude/commands/relevar.md) (skill `relevar-proceso`) |
| Evaluar una automatización existente para reutilizarla | [`/evaluar-automatizacion`](.claude/commands/evaluar-automatizacion.md) |
| El referente quiere cambiar algo | [`/cambio`](.claude/commands/cambio.md) (skill `cambio-referente`) |
| Construir o modificar pasos, conexiones, integraciones | [`/construir <CLAVE-NN>`](.claude/commands/construir.md) — rol `arquitecto` |
| Probar y comparar antes/después | [`/probar`](.claude/commands/probar.md) |
| Estado de la operación, fallos, costos, pausa | [`/operar`](.claude/commands/operar.md) |
| Preguntas sobre el workflow | Responder directo, sin rol |

`arquitecto` **se asume, no se despacha** (los subagentes no anidan). Al conducir un
`/construir`, delegar en `constructor`, `evaluador` y `revisor` está autorizado de forma permanente.
