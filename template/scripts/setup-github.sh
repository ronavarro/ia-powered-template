#!/bin/bash
# =============================================================================
# setup-github.sh — configura en GitHub los controles exigibles del Motor 2.
# Versión Motor 2: una sola rama publicada (main); las aprobaciones por nivel las exige el
# check "autonomia", por eso la protección pide 0 aprobaciones genéricas.
#
#   bash scripts/setup-github.sh --repo ORG/REPO [--approvals 1] [--dry-run]
#
# Requiere gh autenticado con permisos de admin sobre el repo.
# Qué configura:
#   1. Merge: squash por defecto, borrar rama al mergear.
#   2. Protección de main: PR obligatoria, checks requeridos (validar-y-evaluar, autonomia,
#      secrets), sin force-push ni borrado. Aprobaciones: las exige "autonomia" según el nivel.
#   3. Labels del piloto.
# Lo que NO configura: secrets del host de ejecución (no van a GitHub salvo que el workflow
# corra en Actions), AIP_APROBADORES_* (aip.config), CODEOWNERS.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
. "$ROOT/aip.config"

REPO=""; APPROVALS=0; DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO="$2"; shift 2 ;;
    --approvals) APPROVALS="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n 2,20p "$0"; exit 0 ;;
    *) echo "Flag desconocido: $1" >&2; exit 2 ;;
  esac
done
[ -z "$REPO" ] && { echo "Falta --repo ORG/REPO" >&2; exit 2; }
command -v gh >/dev/null || { echo "Falta gh CLI" >&2; exit 1; }

run() { if [ "$DRY" = 1 ]; then echo "[dry-run] $*"; else "$@"; fi; }

echo "==> Settings de merge"
run gh api -X PATCH "repos/$REPO" \
  -f allow_squash_merge=true -f allow_merge_commit=false -f allow_rebase_merge=false \
  -f delete_branch_on_merge=true >/dev/null

protect() { # protect <rama> <aprobaciones>
  local branch="$1" approvals="$2" body
  body=$(cat <<JSON
{
  "required_status_checks": {
    "strict": true,
    "contexts": ["validar-y-evaluar", "autonomia", "secrets"]
  },
  "enforce_admins": false,
  "required_pull_request_reviews": {
    "required_approving_review_count": $approvals,
    "dismiss_stale_reviews": true,
    "require_code_owner_reviews": false
  },
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "required_conversation_resolution": true
}
JSON
)
  echo "==> Protección de '$branch' ($approvals aprobación/es)"
  if [ "$DRY" = 1 ]; then echo "[dry-run] PUT repos/$REPO/branches/$branch/protection"; echo "$body"
  else printf '%s' "$body" | gh api -X PUT "repos/$REPO/branches/$branch/protection" --input - >/dev/null; fi
}

protect "$AIP_BASE_BRANCH" "$APPROVALS"

echo "==> Labels"
label() { run gh label create "$1" --repo "$REPO" --color "$2" --description "$3" --force >/dev/null; }
label "nivel-1"        "C2E0C6" "Contexto y presentación: publica el referente"
label "nivel-2"        "FBCA04" "Reglas del proceso: aprueba el owner"
label "nivel-3"        "D93F0B" "Capacidades y accesos: revisión técnica"
label "piloto-motor2"  "0E8A16" "Entra en la medición del piloto"
label "regresion"      "B60205" "Corrige un error observado en uso real"

echo ""
echo "Listo. Pendiente manual:"
echo "  - aip.config: AIP_APROBADORES_NIVEL2 (owner) y AIP_APROBADORES_NIVEL3 (mantenedor)"
echo "  - Los checks requeridos aparecen después de la primera corrida de cada workflow."
echo "  - Verificar con una PR de prueba de nivel 2 que sin aprobación del owner no se puede publicar."
