# Runbook de operación — {{WORKFLOW_ID}}

> Para quien opera y da soporte. Condición del piloto: **otra persona opera el workflow con esta
> documentación, reconoce un fallo y demuestra la recuperación**.

## Datos del servicio

| Dato | Valor |
|---|---|
| Dónde corre (host, programación o disparador) | <!-- COMPLETAR --> |
| Quién recibe alertas / soporte | <!-- COMPLETAR (y reemplazo) --> |
| Mantenedor técnico | {{MANTENEDOR}} |
| Owner que valida antes de reanudar | {{OWNER}} |
| Variables de entorno necesarias | Ver `.env.example`. Las cargó: <!-- COMPLETAR --> |

## Operación diaria

```bash
python -m aip ejecuciones --n 20          # últimas ejecuciones y su estado
python -m aip estado <id> --traza         # detalle y traza de una ejecución
python -m aip metricas --desde 2026-11-01 > metricas.csv
```

- **Esperando aprobación**: avisar a la persona del rol indicado. La aprobación la registra ella:
  `python -m aip aprobar <id> --decision aprobar|rechazar --por "Nombre" --comentario "..."`.
- **error_validacion**: la entrada no cumple las reglas. Corregir la entrada y volver a ejecutar
  (la clave de idempotencia se libera en errores).
- **error**: ver la traza. Causas típicas: conector (credenciales, sistema caído), salida de IA
  inválida tras reintentos, límite de costo superado.

## Ante un problema que afecta resultados

1. **Pausar** (cualquiera de soporte puede): `python -m aip pausar --motivo "..." --por "Nombre"`.
   Las ejecuciones nuevas y las reanudaciones quedan bloqueadas.
2. Registrar el incidente en `docs/operacion/incidentes.md`.
3. Si lo causó una versión reciente: **volver a la versión anterior** revirtiendo la PR en GitHub
   (genera una PR nueva; se publica con su aprobación). La traza de cada ejecución dice qué
   versión la produjo.
4. El mantenedor confirma la corrección (evaluaciones en verde, caso de regresión agregado).
5. El owner valida y **recién entonces** se levanta la pausa:
   `python -m aip reanudar-operacion --por "Nombre"` (lo hace una persona, no un agente).

## Ensayos de recuperación

| Fecha | Qué se ensayó | Quién operó | Tiempo hasta recuperar | Resultado |
|---|---|---|---|---|
