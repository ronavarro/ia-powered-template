# Piloto — medición y aceptación

## Línea de base (proceso manual)

Antes de usar el workflow, medir el proceso actual con casos comparables. Lo que no se pueda
reconstruir se declara. Archivo: `baseline.md`.

## Registro

`../../metrics/registro-piloto.csv`: una fila por resultado producido, **manual o con el
workflow**, para comparar. Las ejecuciones del runtime aportan tiempos y costo automáticamente
(`python -m aip metricas`); las horas humanas, correcciones y aceptación se cargan a mano.

## Scorecard

| Dimensión | Medida |
|---|---|
| Valor y calidad | Tiempo total por resultado aceptado (incluye revisión y corrección); errores, omisiones y correcciones; costo de operación |
| Uso y autonomía | Usuarios y frecuencia de uso; cambios previstos completados por el referente; escalaciones |
| Continuidad | Fallos, tiempo de recuperación, soporte requerido, operación en ausencia del constructor |
| Reutilización | Esfuerzo de adaptación a otra unidad; partes compartidas vs. configuradas vs. desarrolladas |

Una reducción de tiempo no es automáticamente ahorro de caja ni ingreso: el efecto económico se
valida con Finanzas / Control de Gestión.

## Aceptación del primer MVP

- [ ] Resultado útil y medido frente al proceso anterior, incluyendo revisión y corrección.
- [ ] El referente completó **tres cambios previstos** (p. ej. objetivo, estructura del resultado,
      umbral permitido), los probó y publicó los habilitados **sin que el constructor edite** durante el ejercicio.
- [ ] Otra persona operó el workflow con el runbook, reconoció un fallo y demostró la recuperación.
- [ ] Versión activa, contexto usado, aprobaciones y responsable de soporte identificables.
- [ ] Si se adaptó a otra unidad: qué se reutilizó, qué se configuró y qué se desarrolló.
