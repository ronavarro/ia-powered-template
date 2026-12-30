#!/bin/bash
# =============================================================================
# hooks.test.sh — pruebas de los hooks del Motor 2, por rol (referente / constructor).
#   bash tests/hooks.test.sh
# =============================================================================
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

bash "$ROOT/scripts/new-workflow.sh" --target "$TMP/wf" --id WF-TST-001 --nombre "Prueba" --area Pruebas \
  --key TST --unidad norte --owner O --referente R --mantenedor M >/dev/null
WF="$TMP/wf"
(cd "$WF" && git config user.email t@t && git config user.name t && git add -A && git commit -qm init)
export CLAUDE_PROJECT_DIR="$WF"
H="$WF/.claude/hooks/scripts"

PASS=0; FAIL=0
check() { # check <esperado> <rol> <descripcion> <script> <json>
  local expected="$1" rol="$2" desc="$3" script="$4" json="$5" got
  printf '%s' "$json" | (cd "$WF" && AIP_ROL="$rol" bash "$H/$script" >/dev/null 2>&1); got=$?
  if [ "$got" = "$expected" ]; then PASS=$((PASS+1)); printf '  ok    [%-11s] %s\n' "${rol:-sin rol}" "$desc"
  else FAIL=$((FAIL+1)); printf '  FAIL  [%-11s] %s (esperado %s, obtuvo %s)\n' "${rol:-sin rol}" "$desc" "$expected" "$got"; fi
}
edit() { printf '{"tool_name":"%s","tool_input":{"file_path":"%s"}}' "$1" "$2"; }
bashc() { printf '{"tool_name":"Bash","tool_input":{"command":%s}}' "$(printf '%s' "$1" | python3 -c 'import sys,json;print(json.dumps(sys.stdin.read()))')"; }

echo "pre-edit.sh — referente"
check 0 referente "edita contexto de su unidad"            pre-edit.sh "$(edit Edit "$WF/contexto/unidades/norte/objetivos.md")"
check 0 referente "edita glosario del workflow"            pre-edit.sh "$(edit Edit contexto/workflow/objetivo-y-glosario.md)"
check 0 referente "edita plantilla del resultado"          pre-edit.sh "$(edit Edit "$WF/plantillas/resultado.md.j2")"
check 0 referente "sube VERSION"                           pre-edit.sh "$(edit Edit "$WF/VERSION")"
check 0 referente "crea un caso de evaluación nuevo"       pre-edit.sh "$(edit Write "$WF/evals/casos/01-nuevo.yaml")"
touch "$WF/evals/casos/02-existente.yaml"
check 2 referente "modifica un caso existente (nivel 2)"   pre-edit.sh "$(edit Edit "$WF/evals/casos/02-existente.yaml")"
check 2 referente "edita reglas (nivel 2)"                 pre-edit.sh "$(edit Edit "$WF/reglas/base.yaml")"
check 2 referente "edita prompts (nivel 2)"                pre-edit.sh "$(edit Edit prompts/analizar.md)"
check 2 referente "edita el workflow (nivel 3)"            pre-edit.sh "$(edit Edit "$WF/workflow/workflow.yaml")"
check 2 referente "edita integraciones (nivel 3)"          pre-edit.sh "$(edit Write integraciones/jira.py)"
check 2 referente "edita unidades (nivel 3)"               pre-edit.sh "$(edit Edit unidades/norte.yaml)"
check 2 ""        "sin rol = referente: no edita reglas"   pre-edit.sh "$(edit Edit reglas/base.yaml)"
check 0 referente "lee el workflow"                        pre-edit.sh "$(edit Read "$WF/workflow/workflow.yaml")"

echo "pre-edit.sh — referente con nivel 2 habilitado"
sed -i.bak 's/^AIP_REFERENTE_NIVEL_MAX="1"/AIP_REFERENTE_NIVEL_MAX="2"/' "$WF/aip.config" && rm "$WF/aip.config.bak"
check 0 referente "edita reglas con nivel 2 habilitado"    pre-edit.sh "$(edit Edit reglas/base.yaml)"
check 2 referente "sigue sin editar el workflow"           pre-edit.sh "$(edit Edit workflow/workflow.yaml)"
sed -i.bak 's/^AIP_REFERENTE_NIVEL_MAX="2"/AIP_REFERENTE_NIVEL_MAX="1"/' "$WF/aip.config" && rm "$WF/aip.config.bak"

echo "pre-edit.sh — constructor"
check 0 constructor "edita el workflow"                    pre-edit.sh "$(edit Edit "$WF/workflow/workflow.yaml")"
check 0 constructor "edita reglas"                         pre-edit.sh "$(edit Edit reglas/base.yaml)"
check 0 constructor "crea un conector"                     pre-edit.sh "$(edit Write integraciones/jira.py)"

echo "pre-edit.sh — protegido para todos"
for rol in referente constructor; do
  check 2 "$rol" "edita aip.config"                        pre-edit.sh "$(edit Edit "$WF/aip.config")"
  check 2 "$rol" "edita el runtime aip/"                   pre-edit.sh "$(edit Edit aip/motor.py)"
  check 2 "$rol" "edita políticas del holding"             pre-edit.sh "$(edit Edit contexto/holding/politicas-dagma.md)"
  check 2 "$rol" "edita CI"                                pre-edit.sh "$(edit Edit .github/workflows/ci.yml)"
  check 2 "$rol" "edita sus hooks"                         pre-edit.sh "$(edit Edit .claude/hooks/scripts/pre-edit.sh)"
  check 2 "$rol" "edita settings.local.json (su rol)"      pre-edit.sh "$(edit Write .claude/settings.local.json)"
  check 2 "$rol" "edita una traza de ejecución"            pre-edit.sh "$(edit Edit ejecuciones/x/traza.jsonl)"
  check 2 "$rol" "lee .env"                                pre-edit.sh "$(edit Read "$WF/.env")"
done
check 0 constructor "lee .env.example"                     pre-edit.sh "$(edit Read .env.example)"
check 0 constructor "lee una traza"                        pre-edit.sh "$(edit Read ejecuciones/x/traza.jsonl)"

echo "pre-bash.sh"
check 0 referente "rama de cambio válida"                  pre-bash.sh "$(bashc 'git switch -c cambio/TST-7-objetivo-comercial')"
check 2 referente "rama sin pedido"                        pre-bash.sh "$(bashc 'git switch -c mi-cambio')"
check 2 constructor "commit en main"                       pre-bash.sh "$(bashc 'git commit -m x')"
check 2 constructor "push a main"                          pre-bash.sh "$(bashc 'git push origin main')"
check 2 constructor "--no-verify"                          pre-bash.sh "$(bashc 'git commit --no-verify -m x')"
check 2 constructor "gh pr merge"                          pre-bash.sh "$(bashc 'gh pr merge 3 --squash')"
check 2 constructor "registrar una aprobación"             pre-bash.sh "$(bashc 'python -m aip aprobar 2026-x --decision aprobar --por Yo')"
check 2 constructor "ejecución real"                       pre-bash.sh "$(bashc 'python -m aip ejecutar --entrada e.json --unidad norte')"
check 0 constructor "ejecución de prueba"                  pre-bash.sh "$(bashc 'python -m aip ejecutar --entrada e.json --unidad norte --prueba')"
check 0 referente "correr evaluaciones"                    pre-bash.sh "$(bashc 'python -m aip eval && python -m aip diff --base origin/main')"
check 0 referente "pausar ante un problema"                pre-bash.sh "$(bashc 'python -m aip pausar --motivo x --por Ana')"
check 2 constructor "levantar la pausa"                    pre-bash.sh "$(bashc 'python -m aip reanudar-operacion --por Ana')"
check 2 constructor "sed -i sobre aip.config"              pre-bash.sh "$(bashc "sed -i 's/1/2/' aip.config")"
check 2 constructor "borrar trazas"                        pre-bash.sh "$(bashc 'rm -rf ejecuciones/x')"
check 2 referente "escribir archivos por shell"            pre-bash.sh "$(bashc 'echo hola > contexto/workflow/x.md')"
check 0 referente "escribir en /tmp"                       pre-bash.sh "$(bashc 'python -m aip diff --base origin/main > /tmp/diff.md')"
check 0 constructor "constructor escribe por shell"        pre-bash.sh "$(bashc 'echo x > notas.txt')"
(cd "$WF" && git switch -q -c cambio/TST-1-prueba)
check 0 referente "commit en rama de cambio"               pre-bash.sh "$(bashc 'git add -A && git commit -m "docs: TST-1 objetivo"')"
check 0 referente "push de la rama de cambio"              pre-bash.sh "$(bashc 'git push -u origin cambio/TST-1-prueba')"

echo "post-edit.sh"
check 0 constructor "edición válida no interrumpe"         post-edit.sh "$(edit Edit workflow/workflow.yaml)"
OUT="$(printf '%s' "$(edit Edit reglas/base.yaml)" | (cd "$WF" && printf 'umbral: {valor: 5}\n' > reglas/base.yaml && AIP_ROL=constructor bash "$H/post-edit.sh"))"
if printf '%s' "$OUT" | grep -q '"decision"'; then PASS=$((PASS+1)); echo "  ok    [constructor] regla inválida devuelve el error al agente"
else FAIL=$((FAIL+1)); echo "  FAIL  [constructor] regla inválida devuelve el error al agente"; fi

echo ""
echo "Resultado: $PASS ok, $FAIL fallas"
[ "$FAIL" -eq 0 ]
