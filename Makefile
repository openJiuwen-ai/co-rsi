.PHONY: help lint test st image-liteagent

PYTHON ?= uv run --no-sync python
BASE ?= HEAD
ST_BASE ?= upstream/develop
CONTAINER_CLI ?= docker

help:
	@echo "Targets:"
	@echo "  make lint            Run diff-aware CodeCheck (Python + JS/Biome, BASE=$(BASE)), arch checks, and selection rules"
	@echo "  make test            Run scoped unit tests (Python UT + frontend JS) via select_ut.py and select_fe.py"
	@echo "  make st              Run scoped local system tests with xdist & content cache (ST_BASE=$(ST_BASE), ST_ARGS=--no-cache)"
	@echo "  make image-liteagent Build optional OCI sandbox image corsi-liteagent:latest (CONTAINER_CLI=$(CONTAINER_CLI))"

lint:
	$(PYTHON) scripts/agent_lint/python_rules.py --base $(BASE)
	$(PYTHON) scripts/agent_lint/js_rules.py --base $(BASE)
	$(PYTHON) scripts/agent_lint/check.py
	$(PYTHON) scripts/select_ut.py --check-rules --light
	$(PYTHON) scripts/select_st.py --check-rules --light
	$(PYTHON) scripts/select_fe.py --check-rules

test:
	$(PYTHON) scripts/select_ut.py --run $(UT_ARGS)
	$(PYTHON) scripts/select_fe.py --run $(FE_ARGS)

st:
	$(PYTHON) scripts/select_st.py --run-local --base $(ST_BASE) --head HEAD $(ST_ARGS)

image-liteagent:
	$(CONTAINER_CLI) build -f containers/liteagent.Dockerfile -t corsi-liteagent:latest .
