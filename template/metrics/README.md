# Registro del piloto

Una fila por resultado producido, **manual** (línea de base) o **workflow**, para comparar.

| Columna | Definición |
|---|---|
| `id` | Identificador del caso o pedido |
| `unidad` | Unidad de negocio |
| `modalidad` | `manual` o `workflow` |
| `fecha` | Fecha del resultado (AAAA-MM-DD) |
| `tiempo_total_min` | Desde que llega el insumo hasta el resultado aceptado, incluida la revisión |
| `tiempo_revision_min` | Tiempo humano de revisión y corrección |
| `correcciones` | Cantidad de correcciones antes de aceptar |
| `errores_detectados` | Errores encontrados (en revisión o después) |
| `omisiones` | Información que debía estar y faltó |
| `aceptado` | `si` / `no` / `parcial` según el owner |
| `costo_modelo_usd` | De `python -m aip metricas` (vacío en manual) |
| `ejecucion_aip` | Id de la ejecución del runtime (vacío en manual) |
| `version` | Versión del workflow (vacío en manual) |

No estimar lo que no se sabe: dejar vacío.
