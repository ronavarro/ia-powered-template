# Evaluaciones del workflow

Sin evaluaciones no hay publicación: `python -m aip eval` corre en el CI de cada PR y en cada
cambio del referente. Las evaluaciones son **la forma de saber si un cambio mejora o empeora el
resultado** antes de que llegue a uso real.

## Qué casos incluir

| Tipo | Para qué | Mínimo para el piloto |
|---|---|---|
| Reales representativos | El caso típico produce un resultado aceptable | 3–5, anonimizados |
| Bordes | Datos faltantes, montos límite, formatos raros | 2–3 |
| Fallos esperados | Entrada inválida → se rechaza con un mensaje claro | 1–2 |
| Regresiones | Un error que ocurrió en uso real y no debe repetirse | 1 por incidente |

## Formato (`casos/NN-descripcion.yaml`)

```yaml
nombre: Solicitud completa típica de la unidad
unidad: hip
entrada:
  solicitante: Marketing
  descripcion: ...
respuestas_ia:            # qué devuelve cada paso de IA en modo simulado (rápido, sin costo)
  analizar:
    resumen: ...
    observaciones: [...]
aprobaciones:             # decisiones simuladas de los pasos humanos
  revision: aprobar
esperado:
  estado: completado      # completado | rechazado | error_validacion | error | esperando_aprobacion
  checks:                 # expresiones que deben ser verdaderas
    - calc.largo_descripcion > 10
    - contiene(pasos.analizar.resumen, "riesgo")
  pasos_omitidos: []
  errores_contienen: []
  salida_contiene:
    resultado: ["## Resumen"]
  rubrica:                # con --real, un modelo juez evalúa la salida de IA contra cada criterio
    - El resumen no inventa datos que no estén en la solicitud
```

## Modos

- `python -m aip eval` — simulado: prueba reglas, flujo, plantillas y aprobaciones con respuestas
  de IA fijas. Es lo que corre el CI.
- `python -m aip eval --real` — usa el modelo configurado y evalúa las rúbricas. Tiene costo;
  se corre antes de publicar cambios de nivel 2 o 3 que afecten a la IA (prompts, contexto).
- `python -m aip diff --base origin/main` — antes/después del cambio actual.

## Reglas

- Agregar casos es nivel 1 (suma ejemplos). **Modificar o borrar un caso existente es nivel 2**:
  aflojar una evaluación para que un cambio pase requiere la aprobación del owner.
- Datos anonimizados: sin nombres reales de personas, documentos ni datos bancarios.
