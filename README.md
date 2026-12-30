# dagma-aipowered-template

**Template del Motor 2 - Dagma AI Powered.** Base para "agentizar" procesos de las áreas de
staffing (Legales, Marketing, Finanzas, RR.HH., Compras...) con workflows que combinan reglas
verificables, IA y aprobaciones humanas, y que **el área puede evolucionar por su cuenta** dentro
de límites claros.

> Versión **0.1.0**. Hermano del [`dagma-dev-engine-template`](../dagma-dev-engine-template) (Motor 1 - Dagma Dev Engine): comparte
> la forma de trabajo (contexto versionado, agentes con roles, controles fuera del modelo,
> trazabilidad) y agrega lo propio de un proceso de negocio: definición del workflow, evaluaciones
> de resultado, autonomía del referente, operación y catálogo.

```
Archivo / pedido → validación y cálculos → análisis con IA sobre evidencia → revisión de una persona
                 → resultado y acciones registradas → medición
```

## Base DAGMA + componentes del proceso + configuración de cada unidad

| Capa | Qué es | Quién la mantiene |
|---|---|---|
| **Base DAGMA** | Runtime `aip`, políticas del holding, agentes, hooks, CI, documentación | Transformación (este template) |
| **Componentes del proceso** | Definición del workflow, reglas, prompts, plantillas, conectores, evaluaciones | Constructor del workflow |
| **Contexto y configuración de la unidad** | Objetivos, glosario, tono, umbrales permitidos, conexiones habilitadas | Referente y owner del área |

## Qué trae un workflow creado con el template

| Pieza (plan del Motor 2) | Cómo queda resuelta | Dónde |
|---|---|---|
| **Definición del proceso** | Pasos `regla` · `ia` · `humano` · `integracion` · `salida` en YAML, ejecutables y trasladables a otro orquestador | `workflow/`, `reglas/`, `docs/definicion.md` |
| **Contexto** | Tres niveles: holding (protegido), workflow y unidad. Cada ejecución registra qué fuentes y versión usó | `contexto/` |
| **Agentes de construcción** | `arquitecto` (orquesta), `constructor`, `evaluador`, `revisor`; skills `relevar-proceso` y `cambio-referente` | `.claude/` |
| **Ejecución cotidiana** | Runtime `aip`: valida la entrada, ejecuta, espera aprobaciones, registra la traza | `aip/` · `python -m aip` |
| **Integraciones y configuración** | Conectores con riesgo declarado (lectura / escritura / sensible), habilitados por unidad; credenciales solo en el entorno | `integraciones/`, `unidades/` |
| **Evaluación y publicación** | Casos reales y de fallo, rúbricas para la IA, **antes/después** contra la versión publicada, versión identificable | `evals/`, `python -m aip eval / diff` |
| **Autonomía del área** | Niveles 1-2-3 aplicados por hooks (por rol) y por el check `autonomia` de cada PR | `docs/autonomia.md` |
| **Operación** | Pausa, prevención de duplicados, límites de costo y de pasos de IA, runbook, incidentes, métricas | `docs/operacion/`, `metrics/` |
| **Catálogo** | Ficha por workflow y catálogo consolidado de DAGMA | `catalogo.yaml`, `scripts/catalogo.py` |

## Los dos circuitos

**Construcción** (equipo técnico, `/construir`): pedido → relevamiento → diseño → evaluaciones
primero → construcción → revisión → PR con nivel y antes/después → aprobación → publicación.

**Modificación por el referente** (área, `/cambio`): pedido → aclaración → propuesta y
consecuencias → versión de prueba → evaluación antes/después → aprobación requerida →
publicación → monitoreo.

| Nivel | Ejemplos | Publica |
|---|---|---|
| 1 · Contexto y presentación | objetivos, glosario, estructura del reporte, umbral dentro de su rango, casos nuevos | el referente |
| 2 · Reglas del proceso | umbrales fuera de rango, criterios, instrucciones de la IA | con aprobación del owner |
| 3 · Capacidades y accesos | fuentes, sistemas, unidades, pasos, permisos | con revisión técnica y dueño de datos |

## Uso rápido

```bash
# Crear el repo de un workflow nuevo
bash scripts/new-workflow.sh --target ../wf-legales-contratos \
  --id WF-LEG-001 --nombre "Circuito de solicitud de contratos" --area Legales --key LEG \
  --unidad holding --unidad-nombre "DAGMA Holding" \
  --owner "<owner>" --referente "<referente>" --mantenedor "<mantenedor>"

cd ../wf-legales-contratos
pip install -r requirements.txt && python -m pytest
claude    # /relevar  →  /construir LEG-1  →  /probar
```

Guía paso a paso: **[docs/guia-adopcion.md](docs/guia-adopcion.md)** ·
Cómo arrancar los casos candidatos: **[docs/casos-candidatos.md](docs/casos-candidatos.md)** ·
Relación con el Motor 1: **[docs/de-motor1-a-motor2.md](docs/de-motor1-a-motor2.md)**

## Estructura de este repo

```
dagma-aipowered-template/
├── template/               # lo que recibe cada workflow (runtime aip incluido)
├── scripts/new-workflow.sh # crea un workflow o actualiza su base (--actualizar)
├── scripts/catalogo.py     # catálogo consolidado de workflows
├── tests/                  # hooks por rol y creación/actualización de workflows
├── docs/                   # adopción, casos candidatos, relación con Motor 1
└── VERSION · CHANGELOG.md · Makefile
```

## Desarrollo del template

```bash
make test   # runtime (44) + hooks por rol (57) + creación, autonomía y actualización (38)
make lint   # shellcheck
```

Cada workflow registra la versión de la base en `.aip-version`. Para llevarle una versión nueva:
`scripts/new-workflow.sh --target <repo> --actualizar` (la base se reemplaza; lo propio del
workflow nunca se pisa y las diferencias quedan como `.aip-new`), y se integra por PR.

## Qué no es

- No es una plataforma low-code ni reemplaza a un orquestador corporativo: si se adopta uno, la
  definición (pasos, reglas, prompts, evaluaciones) se traslada.
- No decide por el área: la IA interpreta y propone; las decisiones con efecto las toma una persona.
- No convierte una reducción de tiempo en ahorro o ingreso: eso se valida con Finanzas.
