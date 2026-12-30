# Casos candidatos para los primeros workflows

Propuestas de arranque para los dos frentes conversados. **No son decisiones**: el alcance, los
responsables y la viabilidad se confirman en el relevamiento (`/relevar`). Este documento indica
cómo encajaría cada caso en el template y qué hay que resolver antes de construir.

## A. Legales — circuito de solicitud de contratos del holding

**Estado (20/10/2026):** Cecilia validó el flujo general; Damián pidió detallar elaboración y
revisión; falta definir responsables holding/unidades, facultades de firma, archivo y el piloto
(unidad y tipo de contrato). La negociación sigue siendo humana en la primera etapa. El frente de
gestión societaria sigue en paralelo y **no** queda cubierto por este workflow.

**Repo sugerido:** `WF-LEG-001` · clave `LEG` · unidad inicial a definir (una unidad y un tipo de
contrato recurrente).

| Etapa del circuito propuesto | Tipo de paso en el template | Qué aporta | A definir en el relevamiento |
|---|---|---|---|
| Solicitud con datos mínimos | entrada + `regla` | Rechaza pedidos incompletos con mensaje claro | Tipos de pedido, campos obligatorios, solicitantes habilitados, urgencias |
| Validación y asignación | `regla` (+ `humano` en ambigüedad) | Asigna por reglas simples; sin IA al principio | Qué atiende el holding y qué la unidad; quién decide en ambigüedad |
| Elaboración o revisión | `ia` + `humano` | Borrador desde modelos aprobados o revisión de modelo de contraparte, con revisión profesional | Modelos propios, criterios de revisión, cuándo hay due diligence |
| Validación comercial | `humano` (área solicitante) | Conformidad con objeto, precio y pagos | Quién confirma en cada área |
| Negociación | fuera del workflow (humana) | Registro de versión acordada | Cómo se registra la versión final |
| Aprobaciones y control de firmantes | `regla` (matriz) + `humano` | Matriz por monto/tipo/unidad; control de facultades con fuente vigente | Matriz de aprobación, fuente de poderes, reaprobación si cambian términos |
| Firma | `integracion` (`sensible`) | Envío a firma solo con aprobación previa | Herramienta y excepciones |
| Archivo y fechas | `integracion` + `regla` | Archivo con metadatos y vencimientos/preavisos | Repositorio maestro, nomenclatura, permisos |
| Cierre y aviso | `salida` + `integracion` | Aviso al solicitante; obligaciones futuras con responsable | Criterio de cierre; validar archivo antes de cerrar |

**Primer alcance razonable:** solicitud → validación → asignación → registro y seguimiento de
estado, con un tipo de contrato; IA solo donde ahorre trabajo concreto (por ejemplo, resumen de
un modelo de contraparte para la revisión), con revisión profesional.

**Línea de base a medir:** solicitudes incompletas, tiempo por etapa y total, devoluciones, casos
sin responsable, documentación firmada correctamente archivada, retrabajo. Separar esperas de la
contraparte del trabajo interno.

**Insumos a pedir:** a BetWarrior (Gala y su referente técnico) formulario, estados, reglas de
asignación, esquema de aprobación/firma y un caso anonimizado; a Sistemas, licencias, accesos
entre empresas, repositorio, firma y conectores disponibles.

## B. Marketing — HIP / Rabieta

**Estado:** el plan del Motor 2 propone como primer candidato la preparación y revisión del
**reporte de medios**, aprovechando una automatización existente en HIP (Pablo Ojeda) si Rabieta
tiene una necesidad equivalente. Rodrigo mencionó además el proceso de **toma de pedidos y
diseño**, todavía por definir. Elegir uno para el primer ciclo.

**Repo sugerido:** `WF-MKT-001` · clave `MKT` · unidades `hip` y, si se confirma, `rabieta`
(misma definición, contexto y reglas por unidad).

### B1. Reporte de medios

| Etapa | Tipo de paso | Notas |
|---|---|---|
| Archivo de agencia | `integracion` (`archivos.leer_csv`) | Un formato principal por unidad |
| Adaptación de formato | `regla` | Normalización por unidad (`reglas/<unidad>.yaml`) |
| Validaciones y cálculos | `regla` | Inversión, CPA, desvíos vs. objetivo: los números salen de acá |
| Análisis con IA y contexto aprobado | `ia` | Interpreta desvíos y propone acciones sobre la evidencia |
| Revisión de Marketing | `humano` (referente) | Acepta, corrige o rechaza |
| Reporte y acciones registradas | `salida` (+ `integracion`) | Estructura del reporte = plantilla editable por el referente |

Encaja con la aceptación del MVP: el referente cambia **objetivo comercial** (contexto de la
unidad, nivel 1), **estructura del reporte** (plantilla, nivel 1) y **umbral permitido** (regla
con rango, nivel 1).

Antes de construir: `/evaluar-automatizacion` sobre lo hecho en HIP (demostración completa y
reproducible), y validar con Marketing de Rabieta problema, referente, muestras, accesos y tiempo.

### B2. Toma de pedidos y diseño

Por definir. Preguntas para el relevamiento: quién pide y por qué canal; qué datos mínimos tiene
un pedido de diseño (objetivo, pieza, medidas, fechas, marca); cómo se prioriza y asigna; cuántas
idas y vueltas hay y por qué; cómo se aprueba la pieza final; dónde se archiva. Candidatos
naturales para IA: completar y normalizar el brief, detectar faltantes antes de asignar, resumir
el historial de cambios. La aprobación de la pieza sigue siendo humana.

## Orden sugerido

1. Relevamiento acotado de ambos (una sesión cada uno) para confirmar owner, muestras y métrica.
2. Elegir **un** MVP activo; el otro avanza solo en relevamiento.
3. Construir con el template, medir y transferir; el segundo arranca reutilizando la base y lo
   aprendido.
