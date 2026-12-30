# Cómo se define un workflow

El proceso se describe en archivos versionados y el runtime `aip` lo ejecuta. La misma definición
puede trasladarse a otro orquestador (n8n, Power Automate, Jira Automation) si se decide: los pasos,
reglas, prompts y casos siguen valiendo.

## `workflow/workflow.yaml`

```yaml
id: WF-LEG-001
nombre: Solicitud de contrato
entrada:
  campos:
    sociedad: {tipo: texto, requerido: true}
    monto: {tipo: numero}
    tipo_contrato: {tipo: texto, requerido: true, valores: [servicios, nda, afiliados]}
  clave_idempotencia: [sociedad, tipo_contrato]
permisos:
  - {conector: archivos, acciones: [leer_texto]}
limites: {costo_max_usd: 0.5, pasos_ia_max: 3, reintentos_ia: 1}
pasos:
  - id: validar            # regla: validaciones y cálculos verificables
    tipo: regla
    validaciones:
      - {expr: "entrada.monto is None or entrada.monto >= 0", mensaje: "El monto no puede ser negativo"}
    calculos:
      requiere_finanzas: entrada.monto is not None and entrada.monto >= reglas.umbral_finanzas
  - id: analizar           # ia: interpreta sobre evidencia, salida JSON validada
    tipo: ia
    prompt: prompts/analizar.md
    contexto: [holding, workflow, unidad]
    datos: {tipo: =entrada.tipo_contrato}
    salida_esquema: {type: object, required: [resumen], properties: {resumen: {type: string}}}
  - id: aprobacion         # humano: espera la decisión de una persona
    tipo: humano
    cuando: calc.requiere_finanzas
    rol: owner
    pregunta: "¿Aprobás {{ entrada.tipo_contrato }} de {{ entrada.sociedad }}?"
    si_rechaza: terminar   # o continuar
  - id: registrar          # integracion: solo acciones en «permisos» y conexiones de la unidad
    tipo: integracion
    conector: archivos
    accion: leer_texto
    parametros: {archivo: =entrada.archivo}
  - id: resultado          # salida: documento con plantilla
    tipo: salida
    plantilla: plantillas/resultado.md.j2
    archivo: resultado.md
```

| Tipo | Para qué | Claves |
|---|---|---|
| `regla` | Validar y calcular. Los números salen de acá | `validaciones` (expr, mensaje, severidad), `calculos` |
| `ia` | Leer, resumir, clasificar, redactar sobre evidencia | `prompt`, `contexto`, `datos`, `salida_esquema` |
| `humano` | Decisión de una persona identificada | `rol`, `pregunta`, `si_rechaza` |
| `integracion` | Leer o escribir en otro sistema | `conector`, `accion`, `parametros` |
| `salida` | Documento resultante | `plantilla`, `archivo` |

Todos aceptan `cuando:` (expresión): si es falsa, el paso se omite y queda registrado.

## Expresiones

Disponibles: `entrada.<campo>`, `reglas.<regla>`, `calc.<cálculo>`, `pasos.<paso>.<campo>`,
`unidad.id`, `unidad.nombre`. Operadores: aritmética, comparaciones, `and`/`or`/`not`, `in`,
`x if c else y`. Funciones: `len min max abs sum any all round redondear contiene coincide vacio
minusculas numero texto`. Nada más: sin llamadas a métodos, sin acceso a atributos internos.
En `datos` y `parametros`, un valor que empieza con `=` es una expresión.

## Reglas (`reglas/base.yaml` y `reglas/<unidad>.yaml`)

```yaml
umbral_finanzas:
  valor: 5000000
  descripcion: Monto desde el cual Finanzas aprueba antes de firmar
  unidad_medida: ARS
  editable_por: owner          # o referente (con rango)
dias_alerta_vencimiento:
  valor: 30
  descripcion: Días antes del vencimiento para avisar
  editable_por: referente
  rango: [15, 60]
```

## Prompts y plantillas

- `prompts/*.md`: instrucción en lenguaje claro; variables Jinja (`{{ datos.x }}`). El contexto y
  el esquema de salida se agregan automáticamente.
- `plantillas/*.j2`: Jinja en entorno aislado. Filtros: `moneda`, `porcentaje`, `numero`.

## Límites operativos (aplicados fuera del modelo)

Pausa (`python -m aip pausar`), clave de idempotencia (no procesa dos veces lo mismo), máximo de
pasos de IA, costo máximo por ejecución, reintentos acotados ante salidas inválidas, conexiones
habilitadas por unidad, acciones `sensible` solo con aprobación previa y modo prueba que simula
escrituras.
