# Makefile del template (no se copia a los workflows).
.PHONY: test test-runtime test-hooks test-nuevo lint demo help

help:
	@echo "make test   — runtime + hooks por rol + creación/actualización de workflows"
	@echo "make lint   — shellcheck de los scripts"
	@echo "make demo   — crea un workflow de prueba en /tmp/wf-demo"

test: test-runtime test-hooks test-nuevo

test-runtime:
	cd template && python3 -m pytest -q

test-hooks:
	bash tests/hooks.test.sh

test-nuevo:
	bash tests/new-workflow.test.sh

lint:
	shellcheck -x -e SC1091 scripts/*.sh template/scripts/*.sh template/.claude/hooks/scripts/*.sh template/.claude/hooks/scripts/lib/*.sh tests/*.sh

demo:
	rm -rf /tmp/wf-demo
	bash scripts/new-workflow.sh --target /tmp/wf-demo --id WF-DEMO-001 --nombre "Demo" --area Demo \
	  --key DEMO --unidad demo --owner Owner --referente Referente --mantenedor Mantenedor
	cd /tmp/wf-demo && python3 -m aip validar
