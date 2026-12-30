# Guía del referente

Para la persona del área que aporta conocimiento al workflow y lo ajusta. No hace falta saber
programar: los cambios se piden conversando con Claude y se prueban antes de publicarse.

## Qué es el workflow

Un proceso del área que corre con asistencia de IA. Tiene:

- **Entradas**: lo que necesita para arrancar (un pedido, un archivo, datos).
- **Reglas**: cálculos y criterios fijos (umbrales, validaciones). Los números salen de acá.
- **Pasos de IA**: leen, resumen, clasifican o redactan sobre la evidencia. No deciden solos.
- **Aprobaciones**: personas que deciden cuando hay efecto sobre terceros, dinero o datos.
- **Resultado**: el documento o registro que produce.

Datos del workflow: `catalogo.yaml` (owner, referente, mantenedor, soporte, versión).

## Qué podés cambiar vos

| Podés ajustar y publicar | Necesita aprobación del owner | Lo hace el equipo técnico |
|---|---|---|
| Objetivos, prioridades, tono | Umbrales fuera del rango habilitado | Nuevas fuentes de datos |
| Glosario y conocimiento del negocio | Criterios de clasificación | Registrar o enviar a otro sistema |
| Estructura y redacción del resultado | Cómo razona la IA (instrucciones) | Sumar una unidad |
| Ejemplos nuevos para las pruebas | Cambiar o borrar una prueba existente | Cambiar pasos del proceso |
| Umbrales dentro del rango habilitado | | |

**Ojo con esta diferencia:** sumar conocimiento ("los afiliados suelen pedir pago a 30 días") es
contexto y lo publicás vos. Cambiar una decisión ("los afiliados no necesitan aprobación") es una
regla: la aprueba el owner, aunque lo escribas como un texto.

## Cómo pedir un cambio

En Claude Code, dentro del repositorio del workflow:

```
/cambio quiero que el reporte arranque con las tres alertas más importantes
```

Claude te va a:
1. pedir un ejemplo concreto de lo que querés lograr;
2. mostrarte la propuesta y sus consecuencias (qué resultados cambian);
3. armar una versión de prueba y correr las evaluaciones;
4. mostrarte el **antes y después** con un ejemplo;
5. decirte si lo podés publicar vos o quién tiene que aprobarlo, y dejar todo listo.

Si algo empeora en las pruebas, no se publica: se corrige o se descarta.

## Cómo publicar lo habilitado

Cuando la evaluación está en verde y el cambio es tuyo para publicar, Claude te deja el enlace a la
Pull Request. En GitHub: revisás el reporte de autonomía y el antes/después, y presionás **Merge**.
Desde ese momento, las próximas ejecuciones usan la versión nueva.

## Cómo probar y reconocer errores

- `/probar` corre las pruebas y te explica qué cambió.
- `/operar` te muestra las últimas ejecuciones, las que esperan aprobación y las que fallaron.
- Si un resultado salió mal: pedí con `/cambio` que se **agregue ese caso como prueba**, para que
  no vuelva a pasar.

## Cuándo escalar

| Situación | A quién |
|---|---|
| El resultado es incorrecto en muchos casos o afecta a terceros | Pedí la **pausa** a soporte (o con `/operar`) y avisá al mantenedor |
| Hace falta una fuente, unidad o acción nueva | Mantenedor técnico |
| Cambia una regla o un criterio de negocio | Owner |
| Una excepción que el workflow no contempla | Owner y mantenedor: se releva con `/relevar` |

## Formación mínima (checklist)

- [ ] Conozco entradas, resultados y límites del workflow.
- [ ] Distingo contexto de regla.
- [ ] Hice un cambio de prueba con `/cambio` y vi el antes/después.
- [ ] Sé leer el historial de una ejecución (`/operar`) y reconocer un error.
- [ ] Sé publicar lo habilitado y a quién pedir lo demás.
- [ ] Sé pedir la pausa y la vuelta a la versión anterior.
