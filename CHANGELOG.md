# Changelog — dagma-aipowered-template

Formato: [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) · SemVer.
Cada workflow registra la versión de la base en `.aip-version`.

## [0.1.0] — 2026-10-20

Primera versión, para los primeros workflows del Motor 2 - Dagma AI Powered (candidatos: Legales y Marketing).

### Agregado
- Runtime `aip` (Python, sin orquestador externo): definición YAML con pasos `regla`, `ia`,
  `humano`, `integracion`, `salida`; expresiones seguras; contexto en tres niveles con hash;
  salida de IA validada con esquema y reintentos; aprobaciones humanas con espera y reanudación;
  traza JSONL por ejecución; pausa; idempotencia; límites de costo y de pasos de IA; acciones
  sensibles con aprobación previa; modo prueba que simula escrituras.
- Evaluaciones (`aip eval`), comparación antes/después contra una versión de git (`aip diff`),
  clasificación de cambios por nivel de autonomía con lectura semántica de reglas (`aip nivel`).
- Agentes `arquitecto`, `constructor`, `evaluador`, `revisor`; skills `relevar-proceso` y
  `cambio-referente`; comandos `/relevar`, `/construir`, `/cambio`, `/probar`, `/operar`,
  `/evaluar-automatizacion`.
- Hooks por rol (`AIP_ROL`: referente por defecto, constructor) con niveles de autonomía.
- CI: `validar-y-evaluar`, `autonomia` (aprobaciones por nivel, versión, reporte en la PR),
  `security`.
- Documentación: autonomía, definición, guía del referente, runbook, incidentes, piloto y métricas.
- `scripts/new-workflow.sh` (crear y `--actualizar`), `scripts/catalogo.py`.
