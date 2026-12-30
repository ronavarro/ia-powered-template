# Guía de adopción — de un proceso del área a un workflow operando

Para Transformación, el líder técnico de Automatización e IA Aplicada y el owner del área.

## 0. Antes de crear el repo: ¿es un buen candidato?

| Condición | Cómo se verifica |
|---|---|
| Problema repetitivo con resultado reconocible | Hay casos de las últimas semanas que lo muestran |
| Owner que acepta resultados y referente con tiempo para probar | Nombres y dedicación acordados |
| Entradas y salidas reales disponibles | 5-10 muestras (anonimizables) |
| Accesos autorizados a las fuentes | Dueño del sistema/datos identificado |
| Métrica del proceso actual | Se puede medir o reconstruir tiempo, errores y retrabajo |
| Requisito de confidencialidad claro | IT/Seguridad validó qué datos pueden pasar por el modelo autorizado |

Si falta alguna, se registra como bloqueo con dueño. No hace falta documentar todos los procesos
del área para empezar con uno.

## 1. Crear el repo del workflow

```bash
bash scripts/new-workflow.sh --target ../wf-<area>-<proceso> \
  --id WF-<AREA>-001 --nombre "<qué produce>" --area "<Área>" --key <CLAVE> \
  --unidad <unidad> --unidad-nombre "<Nombre>" \
  --owner "<persona>" --referente "<persona>" --mantenedor "<persona>"
```

Convención: `WF-<ÁREA>-NNN` (`WF-LEG-001`, `WF-MKT-001`). Una unidad inicial; se suman después.

## 2. Configurar el entorno

1. `pip install -r requirements.txt && python -m pytest`
2. `aip.config` (lo edita una persona): modelo autorizado y precios (`AIP_MODELO`,
   `AIP_PRECIO_*`), aprobadores por nivel (`AIP_APROBADORES_NIVEL2` = owner,
   `AIP_APROBADORES_NIVEL3` = mantenedor, usuarios de GitHub), y si el referente puede tocar
   nivel 2 (`AIP_REFERENTE_NIVEL_MAX`).
3. Rol de cada persona en su `.claude/settings.local.json` (no se versiona):
   ```json
   { "env": { "AIP_ROL": "constructor" } }   // equipo técnico
   { "env": { "AIP_ROL": "referente" } }     // área (también es el valor por defecto)
   ```
4. `ANTHROPIC_API_KEY` y credenciales de conectores solo en el entorno del host (`.env.example`).

## 3. Relevar el proceso (`/relevar`)

Con el owner y el referente. Resultado: `docs/proceso/`, glosario en `contexto/workflow/`,
preguntas abiertas con dueño, y la línea de base en `docs/piloto/baseline.md`. Si hay una
automatización previa en otra unidad: `/evaluar-automatizacion` antes de diseñar.

## 4. Construir (`/construir <CLAVE>-1`)

El `arquitecto` diseña los pasos (números en `regla`, IA sobre evidencia, decisiones en `humano`),
el `evaluador` escribe primero los casos con las muestras reales, el `constructor` implementa, el
`revisor` revisa. Al cerrar: `python -m aip validar --estricto` y `python -m aip eval` en verde.

## 5. Publicar en GitHub

1. Crear el repo bajo la organización corporativa y hacer push de `main`.
2. `bash scripts/setup-github.sh --repo ORG/REPO --dry-run` → revisar → correr sin `--dry-run`.
3. **Comprobar los controles**: una PR de nivel 2 sin aprobación del owner no se puede mergear;
   una con un caso que falla tampoco.
4. Registrar en el catálogo DAGMA: `python scripts/catalogo.py <repos...>`.

## 6. Ponerlo a operar

- Definir dónde corre (host, disparador programado o manual) y quién da soporte:
  `docs/operacion/runbook.md`.
- Ensayo con histórico en modo prueba (`--prueba`), comparación con el resultado manual.
- Uso limitado con revisión humana; registro en `metrics/registro-piloto.csv`.
- **Ensayo de recuperación**: pausar, volver a la versión anterior, reanudar con validación del owner.

## 7. Transferir al área

- Formación mínima del referente: `docs/guia-referente.md` (checklist al final).
- Ejercicio de aceptación: el referente hace **tres cambios previstos** con `/cambio` (p. ej.
  objetivo, estructura del resultado, umbral permitido), los prueba y publica los habilitados sin
  que el constructor edite.
- Otra persona opera con el runbook, reconoce un fallo y demuestra la recuperación.

## 8. Medir y decidir

Scorecard de `docs/piloto/README.md` contra la línea de base. Decisión registrada: continuar,
ajustar o ampliar (otra unidad: `unidades/<u>.yaml` + `contexto/unidades/<u>/` + reglas propias).

## Actualizar la base

```bash
bash scripts/new-workflow.sh --target ../wf-<...> --actualizar
```

Reemplaza los componentes de la base (runtime, políticas, agentes, hooks, CI) y deja como
`.aip-new` lo que cambió en archivos propios del workflow. Se revisa y se integra por PR de nivel 3.
