#!/bin/bash
# =============================================================================
# new-workflow.test.sh — crea workflows de prueba y verifica creación, ciclo básico y actualización.
#   bash tests/new-workflow.test.sh
# =============================================================================
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
assert() { if eval "$2"; then PASS=$((PASS+1)); printf '  ok    %s\n' "$1"; else FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$1"; fi; }
NW="$ROOT/scripts/new-workflow.sh"

echo "Creación"
W="$TMP/wf-mkt"
bash "$NW" --target "$W" --id WF-MKT-001 --nombre "Reporte de medios | agencias & canales" --area Marketing \
  --key MKT --unidad hip --unidad-nombre "HIP" --owner "Owner M" --referente "Ref M" --mantenedor "Mant M" >/dev/null 2>&1
assert "crea el repo con git en main"               "[ \"\$(git -C '$W' symbolic-ref --short HEAD)\" = main ]"
assert "sin placeholders {{MAYÚSCULAS}}"           "! grep -rlE '\{\{[A-Z_]+\}\}' '$W' --exclude-dir=.git >/dev/null"
assert "nombre con | y & bien reemplazado"          "grep -q 'Reporte de medios | agencias & canales' '$W/catalogo.yaml'"
assert "carpeta de contexto de la unidad"           "[ -f '$W/contexto/unidades/hip/objetivos.md' ]"
assert "archivo de la unidad"                       "grep -q '^id: hip' '$W/unidades/hip.yaml'"
assert "aip.config con id y clave"                  "grep -q 'AIP_WORKFLOW_ID=\"WF-MKT-001\"' '$W/aip.config' && grep -q 'AIP_TICKET_KEY=\"MKT\"' '$W/aip.config'"
assert "aip.config es shell válido"                 "bash -n '$W/aip.config'"
assert ".aip-version registrado"                    "grep -q '^workflow=WF-MKT-001' '$W/.aip-version'"
assert "hooks ejecutables"                          "[ -x '$W/.claude/hooks/scripts/pre-edit.sh' ]"
assert "settings.json válido"                       "python3 -m json.tool '$W/.claude/settings.json' >/dev/null"
assert "pruebas del runtime pasan en el repo nuevo" "(cd '$W' && python3 -m pytest -q >/dev/null 2>&1)"
assert "validar: sin errores (con pendientes)"      "(cd '$W' && python3 -m aip validar >/dev/null 2>&1)"
assert "validar --estricto falla por pendientes"    "! (cd '$W' && python3 -m aip validar --estricto >/dev/null 2>&1)"
assert "eval falla sin casos"                       "! (cd '$W' && python3 -m aip eval >/dev/null 2>&1)"

echo "Ciclo básico sobre el esqueleto"
cat > "$W/evals/casos/01-basico.yaml" <<'EOF'
nombre: Solicitud típica
unidad: hip
entrada: {solicitante: Marketing, descripcion: Revisar el reporte semanal de medios}
respuestas_ia:
  analizar: {resumen: Reporte semanal sin desvíos, observaciones: [Inversión dentro de lo previsto]}
aprobaciones: {revision: aprobar}
esperado:
  estado: completado
  checks: [calc.largo_descripcion > 10]
  salida_contiene: {resultado: ["Reporte semanal sin desvíos", "HIP"]}
EOF
assert "el esqueleto corre de punta a punta"        "(cd '$W' && python3 -m aip eval >/dev/null 2>&1)"
echo '{"solicitante": "Mkt", "descripcion": "Prueba manual"}' > "$TMP/e.json"
printf 'analizar: {resumen: ok, observaciones: []}\n' > "$TMP/r.yaml"
OUT="$(cd "$W" && python3 -m aip ejecutar --entrada "$TMP/e.json" --unidad hip --prueba --simulado "$TMP/r.yaml" 2>&1)"
assert "ejecución de prueba queda esperando revisión" "printf '%s' \"\$OUT\" | grep -q ESPERANDO_APROBACION"
RUN="$(printf '%s' "$OUT" | sed -n 's/^Ejecución \([^ ]*\).*/\1/p')"
assert "la persona aprueba y se completa"           "(cd '$W' && python3 -m aip aprobar '$RUN' --decision aprobar --por 'Ref M' | grep -q COMPLETADO)"
assert "la traza registra la aprobación"            "grep -q '\"por\": \"Ref M\"' '$W/ejecuciones/$RUN/traza.jsonl'"

echo "Validaciones"
assert "rechaza id con formato inválido"            "! bash '$NW' --target '$TMP/x' --id LEG-1 --nombre x --area x --key LEG --unidad u --owner o --referente r --mantenedor m >/dev/null 2>&1"
assert "rechaza unidad con mayúsculas"              "! bash '$NW' --target '$TMP/x' --id WF-X-001 --nombre x --area x --key X1 --unidad HIP --owner o --referente r --mantenedor m >/dev/null 2>&1"
assert "no pisa un directorio con contenido"        "! bash '$NW' --target '$W' --id WF-X-001 --nombre x --area x --key X1 --unidad u --owner o --referente r --mantenedor m >/dev/null 2>&1"
assert "dry-run no escribe"                         "bash '$NW' --target '$TMP/dry' --id WF-X-001 --nombre x --area x --key XX --unidad u --owner o --referente r --mantenedor m --dry-run >/dev/null 2>&1 && [ ! -e '$TMP/dry' ]"

echo "Actualización de la base"
echo "# modificado localmente" >> "$W/aip/motor.py"
echo "Instrucción propia del área." > "$W/prompts/analizar.md"
cp "$W/contexto/unidades/hip/objetivos.md" "$TMP/obj.bak"
OUT="$(bash "$NW" --target "$W" --actualizar 2>&1)"
assert "actualizar termina OK"                      "printf '%s' \"\$OUT\" | grep -q 'actualizado'"
assert "restaura un archivo de la base"             "! grep -q 'modificado localmente' '$W/aip/motor.py'"
assert "no pisa un archivo propio del workflow"     "grep -qx 'Instrucción propia del área.' '$W/prompts/analizar.md'"
assert "deja la versión del template como .aip-new" "[ -f '$W/prompts/analizar.md.aip-new' ]"
assert "no toca lo que no cambió"                   "cmp -s '$TMP/obj.bak' '$W/contexto/unidades/hip/objetivos.md' && [ ! -f '$W/contexto/unidades/hip/objetivos.md.aip-new' ]"
assert "recupera los datos del catálogo"            "grep -q 'Reporte de medios' '$W/catalogo.yaml' && ! grep -rqE '\{\{[A-Z_]+\}\}' '$W/aip' '$W/.claude'"
assert "no vuelve a crear casos ni la definición"   "[ -f '$W/evals/casos/01-basico.yaml' ] && [ ! -f '$W/workflow/workflow.yaml.aip-new' ]"

echo "Check de autonomía en una PR"
W3="$TMP/wf-pr"
bash "$NW" --target "$W3" --id WF-PR-001 --nombre "PR" --area x --key PR --unidad norte --owner o --referente r --mantenedor m >/dev/null 2>&1
sed -i.bak -e 's/^AIP_APROBADORES_NIVEL2=""/AIP_APROBADORES_NIVEL2="owner-gh"/' -e 's/^AIP_APROBADORES_NIVEL3=""/AIP_APROBADORES_NIVEL3="mant-gh"/' "$W3/aip.config" && rm "$W3/aip.config.bak"
printf 'umbral:\n  valor: 10\n  descripcion: Umbral de prueba\n  editable_por: referente\n  rango: [5, 20]\n' > "$W3/reglas/base.yaml"
G() { git -C "$W3" -c user.email=t@t -c user.name=t "$@" >/dev/null 2>&1; }
G add -A; G commit -qm base; G switch -qc cambio/PR-1-ajuste
PRC() { (cd "$W3" && python3 scripts/pr_checks.py --base main --rama "${1:-cambio/PR-1-ajuste}" --aprobadores "${2:-}" --salida /dev/null >/dev/null 2>&1); }
echo "Objetivo nuevo" > "$W3/contexto/unidades/norte/objetivos.md"
sed -i.bak 's/valor: 10/valor: 12/' "$W3/reglas/base.yaml" && rm "$W3/reglas/base.yaml.bak"
assert "nivel 1 sin subir VERSION: falla"           "! PRC"
echo "0.1.1" > "$W3/VERSION"
assert "nivel 1 con VERSION: pasa sin aprobaciones" "PRC"
assert "rama sin pedido: falla"                     "! PRC mi-rama"
sed -i.bak 's/valor: 12/valor: 50/' "$W3/reglas/base.yaml" && rm "$W3/reglas/base.yaml.bak"
assert "nivel 2 sin owner: falla"                   "! PRC"
assert "nivel 2 con owner: pasa"                    "PRC cambio/PR-1-ajuste owner-gh"
sed -i.bak 's/^permisos: \[\]/permisos: [{conector: archivos, acciones: [leer_texto]}]/' "$W3/workflow/workflow.yaml" && rm "$W3/workflow/workflow.yaml.bak"
assert "nivel 3 con owner pero sin mantenedor: falla" "! PRC cambio/PR-1-ajuste owner-gh"
assert "nivel 2+3 con owner y mantenedor: pasa"     "PRC cambio/PR-1-ajuste 'owner-gh mant-gh'"

echo "Catálogo"
W2="$TMP/wf-leg"
bash "$NW" --target "$W2" --id WF-LEG-001 --nombre "Circuito de contratos" --area Legales --key LEG \
  --unidad holding --owner "Owner L" --referente "Ref L" --mantenedor "Mant L" >/dev/null 2>&1
# shellcheck disable=SC2034  # se usa dentro de assert (eval)
CAT="$(python3 "$ROOT/scripts/catalogo.py" "$W" "$W2" 2>&1)"
assert "catálogo con los dos workflows"             "printf '%s' \"\$CAT\" | grep -q WF-MKT-001 && printf '%s' \"\$CAT\" | grep -q WF-LEG-001"
assert "catálogo muestra versión de la base"        "printf '%s' \"\$CAT\" | grep -q '| 0.1.0 | 0.1.0 |'"

echo ""
echo "Resultado: $PASS ok, $FAIL fallas"
[ "$FAIL" -eq 0 ]
