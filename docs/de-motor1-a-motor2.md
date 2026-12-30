# Del Motor 1 - Dagma Dev Engine al Motor 2 - Dagma AI Powered

Los dos templates comparten la forma de trabajo; difieren en qué se construye y quién lo evoluciona.

| | Motor 1 - Dagma Dev Engine (`dagma-dev-engine-template`) | Motor 2 - Dagma AI Powered (`dagma-aipowered-template`) |
|---|---|---|
| Qué se mejora | La entrega de software de un equipo de desarrollo | Un proceso de negocio de un área de staffing |
| Se instala sobre | El repo de una aplicación existente | Un repo nuevo por workflow |
| Quién trabaja con los agentes | Desarrolladores | Constructor técnico **y** referente del área |
| Unidad de cambio | Ticket → PR → versión de la aplicación | Pedido → PR → versión del workflow |
| Qué se prueba | Código (tests, lint, build) | Resultado del proceso (evaluaciones con casos reales, rúbricas, antes/después) |
| Autonomía | Un solo nivel: todo pasa por revisión técnica | Tres niveles: el referente publica contexto y presentación |
| Runtime | El de la aplicación | `aip` (definición YAML ejecutable y trazable) |
| Medición | Entrega, estabilidad, costo, valor (DORA + ticket a producción) | Tiempo por resultado aceptado, calidad, uso, autonomía, continuidad, reutilización |

## Lo compartido (Fundación común)

- **Contexto versionado** en el repo; la conversación es contexto de corto plazo.
- **Agentes con roles** y un orquestador que se asume en la sesión principal (`tech-lead` /
  `arquitecto`), con tabla de asignación antes de delegar y revisión independiente de solo lectura.
- **Controles fuera del modelo**: hooks que bloquean al agente y checks requeridos en GitHub.
  Mismos patrones: secretos, rutas protegidas (incluidos los propios controles), ramas con
  pedido, sin `--no-verify`, sin push a ramas publicadas, sin merge por agentes.
- **Trazabilidad**: cada cambio ligado a un pedido y a una versión; en el Motor 2, además, cada
  ejecución ligada a versión, contexto, modelo, costo y aprobaciones.
- **Plantillas versionadas** con registro de la versión de base en cada derivado
  (`.engine-version` / `.aip-version`) y actualización por PR.

## Lo que agrega el Motor 2

- Pasos tipados (`regla`, `ia`, `humano`, `integracion`, `salida`) y el principio "los números
  de reglas, la IA sobre evidencia, las decisiones de personas".
- Rol `referente` con hooks que limitan qué puede editar, y el check `autonomia` que exige la
  aprobación del nivel en cada PR.
- Evaluaciones de resultado con antes/después contra la versión publicada.
- Límites operativos: pausa, idempotencia, costo y pasos de IA máximos, acciones sensibles con
  aprobación previa, modo prueba que simula escrituras.
- Catálogo de workflows del holding.

## Evolución prevista

Cuando haya 2-3 workflows funcionando, extraer a componentes compartidos lo que se repita
(conectores comunes como Jira o SharePoint, políticas del holding, tableros de métricas) y
evaluar si conviene un orquestador corporativo. La definición del workflow está pensada para
poder trasladarse.
