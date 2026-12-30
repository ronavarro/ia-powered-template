# Contexto del workflow — tres niveles

| Carpeta | Qué contiene | Quién lo cambia | Nivel |
|---|---|---|---|
| `holding/` | Políticas comunes de DAGMA: tono institucional, datos personales, límites de uso de IA. Viene de la base | Transformación (protegido) | 3 |
| `workflow/` | Objetivo del proceso, glosario, criterios de calidad, ejemplos de buen resultado | Referente con evaluaciones | 1 |
| `unidades/<unidad>/` | Objetivos, particularidades y tono de cada unidad | Referente de esa unidad | 1 |

Reglas para escribir contexto:

- **Agregar conocimiento no es cambiar una regla.** Si un texto cambia una definición, un umbral o
  un cálculo vigente, no va acá: es un cambio de regla (`reglas/`, nivel 2).
- **Fuentes identificadas.** Cada archivo dice de dónde sale y cuándo se actualizó.
- **Sin datos privados.** Documentos confidenciales quedan en su repositorio autorizado; acá va el
  conocimiento necesario para el proceso, no copias de expedientes o contratos.
- Archivos Markdown (`.md`). El runtime los incluye en cada paso de IA según el campo `contexto`.
