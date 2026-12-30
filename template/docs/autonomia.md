# Niveles de autonomía

El área puede evolucionar su workflow sin depender del constructor para cada ajuste, dentro de
límites claros. Cada cambio se clasifica en un nivel y sigue la aprobación de ese nivel.

| Nivel | Qué cambia | Ejemplos | Quién aprueba / publica | Dónde vive |
|---|---|---|---|---|
| **1 — Contexto y presentación** | Conocimiento, objetivos, tono, glosario, estructura de la salida, ejemplos nuevos, umbrales dentro del rango habilitado | "El objetivo del trimestre ahora es retención", "sumá una sección de próximos pasos", "bajá el umbral de alerta de 15 % a 12 %" (si el rango lo permite) | El **referente** publica cuando las evaluaciones pasan | `contexto/workflow/`, `contexto/unidades/`, `plantillas/`, `VERSION`, casos nuevos en `evals/casos/`, valores de reglas con `editable_por: referente` dentro de `rango` |
| **2 — Reglas del proceso** | Umbrales fuera de rango o reservados, clasificación, frecuencia, condiciones, instrucciones de la IA, casos existentes | "Los contratos de afiliados no requieren aprobación", "cambiá cómo la IA prioriza" | El **owner** aprueba en la PR; revisión técnica si cambia alcance u operación | `reglas/`, `prompts/`, casos existentes de `evals/casos/` |
| **3 — Capacidades y accesos** | Pasos, conexiones nuevas, datos de otra unidad, acciones sobre sistemas, permisos, límites, código | "Que registre el resultado en Jira", "que lea la planilla de Rabieta" | **Mantenedor técnico** + autorización del **dueño de datos/sistema**; Seguridad y Privacidad según riesgo | `workflow/`, `integraciones/`, `unidades/`, `catalogo.yaml`, todo lo demás |

Rutas **protegidas** (nadie las cambia desde un agente; las cambia una persona por PR): runtime
`aip/`, políticas `contexto/holding/`, `aip.config`, CI y hooks.

## Casos especiales

- **Contexto que cambia una regla es una regla.** Agregar conocimiento ("los afiliados suelen pedir
  pago a 30 días") es nivel 1; cambiar una definición o un cálculo vigente ("los afiliados no
  requieren aprobación") es nivel 2, aunque se escriba en un `.md`. La clasificación automática no
  puede detectarlo: lo verifican el agente al proponer, el `revisor` y quien aprueba.
- **Casos de evaluación**: agregar uno nuevo es nivel 1 (suma control); modificar o borrar uno
  existente es nivel 2 (podría aflojar el control).
- **Reglas con rango**: el owner decide qué reglas puede mover el referente (`editable_por:
  referente`) y entre qué valores (`rango` o `valores_permitidos`). Cambiar esos límites es nivel 2.
- `AIP_REFERENTE_NIVEL_MAX="2"` en `aip.config` permite que el referente edite también nivel 2
  desde su sesión; la aprobación del owner en la PR se sigue exigiendo.

## Cómo se hace cumplir

| Control | Dónde | Tipo |
|---|---|---|
| El agente del referente no edita archivos de nivel superior al habilitado | Hooks `.claude/hooks/` (`AIP_ROL=referente`) | Bloqueante para el agente |
| Nadie edita rutas protegidas desde un agente | Hooks | Bloqueante para el agente |
| Nivel calculado en cada PR; nivel 2 exige aprobación del owner y nivel 3 del mantenedor | Check `autonomia` (`AIP_APROBADORES_NIVEL2/3`) | Bloqueante (GitHub) |
| Evaluaciones en verde y definición válida | Check `validar-y-evaluar` | Bloqueante (GitHub) |
| Versión subida | Check `autonomia` | Bloqueante (GitHub) |
| Ningún caso que pasaba ahora falla | Reporte antes/después en la PR + revisión de quien aprueba | Revisión |
| Contexto que en realidad cambia una regla | `revisor` + quien aprueba | Revisión |

Los hooks protegen al agente de sí mismo; los controles de GitHub son los exigibles. Ambos
dependen de que `scripts/setup-github.sh` haya marcado los checks como requeridos.
