#!/bin/bash
# =============================================================================
# new-workflow.sh — crea el repositorio de un workflow nuevo del Motor 2 a partir del template,
# o actualiza uno existente a la versión actual de la base.
#
# Crear:
#   bash scripts/new-workflow.sh --target ../wf-legales-contratos \
#     --id WF-LEG-001 --nombre "Circuito de solicitud de contratos" --area Legales \
#     --key LEG --unidad holding --unidad-nombre "DAGMA Holding" \
#     --owner "Nombre Apellido" --referente "Nombre Apellido" --mantenedor "Nombre Apellido"
#
# Actualizar la base de un workflow existente:
#   bash scripts/new-workflow.sh --target ../wf-legales-contratos --actualizar
#
#   Componentes de la base (aip/, contexto/holding/, .claude/, .github/, scripts/, docs
#   genéricos): se reemplazan; nadie los edita en el workflow (están protegidos).
#   Archivos propios del workflow (definición, reglas, prompts, contexto, casos): nunca se pisan;
#   si la versión del template difiere, se deja <archivo>.aip-new para revisar.
#
# No hace commits ni toca GitHub (eso lo decide una persona).
# =============================================================================
set -euo pipefail

TPL_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PAYLOAD="$TPL_ROOT/template"
VERSION="$(cat "$TPL_ROOT/VERSION")"

TARGET=""; ID=""; NOMBRE=""; AREA=""; KEY=""; UNIDAD=""; UNIDAD_NOMBRE=""
OWNER=""; REFERENTE=""; MANTENEDOR=""; ACTUALIZAR=0; DRY=0

usage() { sed -n 2,22p "$0" | sed 's/^# \{0,1\}//'; }
err() { echo "[ERROR] $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --id) ID="$2"; shift 2 ;;
    --nombre) NOMBRE="$2"; shift 2 ;;
    --area) AREA="$2"; shift 2 ;;
    --key) KEY="$2"; shift 2 ;;
    --unidad) UNIDAD="$2"; shift 2 ;;
    --unidad-nombre) UNIDAD_NOMBRE="$2"; shift 2 ;;
    --owner) OWNER="$2"; shift 2 ;;
    --referente) REFERENTE="$2"; shift 2 ;;
    --mantenedor) MANTENEDOR="$2"; shift 2 ;;
    --actualizar) ACTUALIZAR=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) usage; err "Flag desconocido: $1" ;;
  esac
done
[ -z "$TARGET" ] && { usage; err "Falta --target"; }

# Rutas que pertenecen a la base (se reemplazan al actualizar).
BASE_RE='^(aip/|contexto/holding/|\.claude/|\.github/|scripts/|integraciones/(archivos|_plantilla_conector)\.py$|docs/(autonomia|definicion|guia-referente)\.md$|evals/README\.md$|contexto/README\.md$|requirements\.txt$|pytest\.ini$|tests/test_integraciones\.py$|\.gitignore$|\.env\.example$)'

TPL_SHA="$(git -C "$TPL_ROOT" rev-parse --short HEAD 2>/dev/null || echo sin-git)"
if git -C "$TPL_ROOT" rev-parse >/dev/null 2>&1 && [ -n "$(git -C "$TPL_ROOT" status --porcelain 2>/dev/null)" ]; then
  TPL_SHA="$TPL_SHA-modificado"
fi

if [ "$ACTUALIZAR" -eq 1 ]; then
  [ -f "$TARGET/aip.config" ] || err "'$TARGET' no parece un workflow del Motor 2 (falta aip.config)"
  TARGET="$(cd "$TARGET" && pwd)"
  # Recuperar los valores del workflow para los placeholders.
  # shellcheck source=/dev/null
  . "$TARGET/aip.config"
  ID="$AIP_WORKFLOW_ID"; KEY="$AIP_TICKET_KEY"
  val() { sed -n "s/^$1: *\"\{0,1\}\([^\"]*\)\"\{0,1\} *\(#.*\)\{0,1\}$/\1/p" "$TARGET/catalogo.yaml" | head -1; }
  NOMBRE="$(val proposito)"; AREA="$(val area)"; OWNER="$(val owner)"; REFERENTE="$(val referente)"; MANTENEDOR="$(val mantenedor)"
  UNIDAD="$(sed -n 's/^unidades: *\[\([^],]*\).*/\1/p' "$TARGET/catalogo.yaml" | tr -d ' ')"
  UNIDAD_NOMBRE="$(sed -n 's/^nombre: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p' "$TARGET/unidades/$UNIDAD.yaml" 2>/dev/null | head -1)"
  [ -z "$UNIDAD_NOMBRE" ] && UNIDAD_NOMBRE="$UNIDAD"
else
  for v in ID NOMBRE AREA KEY UNIDAD OWNER REFERENTE MANTENEDOR; do
    [ -n "${!v}" ] || err "Falta --$(echo "$v" | tr 'A-Z_' 'a-z-')"
  done
  printf '%s' "$ID" | grep -qE '^WF-[A-Z0-9]+-[0-9]{3}$' || err "--id debe tener el formato WF-<AREA>-NNN (p. ej. WF-LEG-001)"
  printf '%s' "$KEY" | grep -qE '^[A-Z][A-Z0-9]+$' || err "--key en mayúsculas (p. ej. LEG)"
  printf '%s' "$UNIDAD" | grep -qE '^[a-z][a-z0-9_]*$' || err "--unidad en minúsculas, sin espacios (p. ej. hip, rabieta, holding)"
  [ -z "$UNIDAD_NOMBRE" ] && UNIDAD_NOMBRE="$UNIDAD"
  if [ -e "$TARGET" ] && [ -n "$(ls -A "$TARGET" 2>/dev/null)" ]; then
    err "'$TARGET' ya existe y no está vacío. Para actualizar un workflow existente usá --actualizar."
  fi
  [ "$DRY" -eq 1 ] || mkdir -p "$TARGET"
  [ "$DRY" -eq 1 ] || TARGET="$(cd "$TARGET" && pwd)"
fi

sed_escape() { printf '%s' "$1" | sed -e 's/[\\|&]/\\&/g'; }
SUBS=(-e "s|{{WORKFLOW_ID}}|$(sed_escape "$ID")|g"
      -e "s|{{WORKFLOW_NOMBRE}}|$(sed_escape "$NOMBRE")|g"
      -e "s|{{AREA}}|$(sed_escape "$AREA")|g"
      -e "s|{{TICKET_KEY}}|$(sed_escape "$KEY")|g"
      -e "s|{{UNIDAD}}|$(sed_escape "$UNIDAD")|g"
      -e "s|{{UNIDAD_NOMBRE}}|$(sed_escape "$UNIDAD_NOMBRE")|g"
      -e "s|{{OWNER}}|$(sed_escape "$OWNER")|g"
      -e "s|{{REFERENTE}}|$(sed_escape "$REFERENTE")|g"
      -e "s|{{MANTENEDOR}}|$(sed_escape "$MANTENEDOR")|g"
      -e "s|{{TEMPLATE_VERSION}}|$(sed_escape "$VERSION")|g")

render() { # render <origen> <destino>
  mkdir -p "$(dirname "$2")"
  sed "${SUBS[@]}" "$1" > "$2"
  case "$2" in *.sh) chmod +x "$2" ;; esac
}

CREADOS=0; REEMPLAZADOS=0; IGUALES=0; PROPUESTOS=()
TMP="$(mktemp)"; trap 'rm -f "$TMP"' EXIT
while IFS= read -r -d '' src; do
  rel="${src#"$PAYLOAD"/}"
  case "$rel" in *__pycache__*|*.pyc|.pytest_cache/*) continue ;; esac
  dest_rel="$(printf '%s' "$rel" | sed "${SUBS[@]}")"
  dst="$TARGET/$dest_rel"
  sed "${SUBS[@]}" "$src" > "$TMP"
  if [ ! -e "$dst" ]; then
    CREADOS=$((CREADOS + 1))
    [ "$DRY" -eq 1 ] || render "$src" "$dst"
  elif cmp -s "$TMP" "$dst"; then
    IGUALES=$((IGUALES + 1))
  elif printf '%s' "$dest_rel" | grep -qE "$BASE_RE"; then
    REEMPLAZADOS=$((REEMPLAZADOS + 1))
    [ "$DRY" -eq 1 ] || render "$src" "$dst"
  else
    PROPUESTOS+=("$dest_rel")
    [ "$DRY" -eq 1 ] || render "$src" "$dst.aip-new"
  fi
done < <(find "$PAYLOAD" -type f ! -name '.DS_Store' -print0 | sort -z)

if [ "$DRY" -eq 0 ]; then
  cat > "$TARGET/.aip-version" <<EOF
template=dagma-aipowered-template
version=$VERSION
commit=$TPL_SHA
fecha=$(date -u +%Y-%m-%dT%H:%M:%SZ)
workflow=$ID
EOF
  if [ "$ACTUALIZAR" -eq 0 ] && ! git -C "$TARGET" rev-parse --git-dir >/dev/null 2>&1; then
    git -C "$TARGET" init -q -b main
  fi
fi

echo ""
if [ "$ACTUALIZAR" -eq 1 ]; then
  echo "== Workflow $ID actualizado a dagma-aipowered-template v$VERSION ($TPL_SHA)"
else
  echo "== Workflow $ID creado con dagma-aipowered-template v$VERSION ($TPL_SHA) → $TARGET"
fi
[ "$DRY" -eq 1 ] && echo "   (dry-run: no se escribió nada)"
echo "   Nuevos: $CREADOS · Base reemplazada: $REEMPLAZADOS · Sin cambios: $IGUALES"
if [ "${#PROPUESTOS[@]}" -gt 0 ]; then
  echo "   Archivos propios con versión nueva del template (revisar <archivo>.aip-new):"
  printf '     - %s\n' "${PROPUESTOS[@]}"
fi
if [ "$ACTUALIZAR" -eq 0 ]; then
  cat <<EOF

Próximos pasos (docs/guia-adopcion.md del template):
  1. cd "$TARGET" && pip install -r requirements.txt && python -m pytest
  2. Configurar roles: .claude/settings.local.json con {"env": {"AIP_ROL": "constructor"}} para
     el equipo técnico y {"env": {"AIP_ROL": "referente"}} para el área.
  3. claude  →  /relevar   (proceso, reglas, ejemplos reales)
  4. claude  →  /construir $KEY-1   (definición, evaluaciones, conectores)
  5. python -m aip validar --estricto && python -m aip eval
  6. Crear el repo en GitHub, completar AIP_APROBADORES_* y correr scripts/setup-github.sh
  7. Registrar el workflow en el catálogo DAGMA (scripts/catalogo.py del template)
EOF
fi
