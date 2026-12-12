PYTHON ?= python3.11
VENV := .venv
PY := $(VENV)/bin/python
export HF_HOME ?= $(CURDIR)/.cache/huggingface
export HF_HUB_DISABLE_TELEMETRY := 1
export HF_HUB_DISABLE_IMPLICIT_TOKEN := 1
export TOKENIZERS_PARALLELISM := false
export PIP_CACHE_DIR := $(CURDIR)/.cache/pip

.PHONY: setup quickstart demo test index fetch eval
setup:
	rm -f $(VENV)/.setup-complete
	$(PYTHON) -m venv $(VENV)
ifeq ($(shell uname -s)-$(shell uname -m),Linux-x86_64)
	$(PY) -m pip install "$$(sed -n '/^torch==/p' requirements.txt)" --index-url https://download.pytorch.org/whl/cpu
endif
	$(PY) -m pip install -r requirements.txt
	$(PY) -m cited_rag.rerank
	touch "$$HF_HOME/.cited-rag-models-ready" $(VENV)/.setup-complete

# The demo builds the index on first use and reuses it on later runs.
quickstart:
	@if [ ! -x "$(PY)" ] || [ ! -f "$(VENV)/.setup-complete" ] || \
	    [ ! -f "$$HF_HOME/.cited-rag-models-ready" ]; then $(MAKE) setup; fi
	$(MAKE) demo
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.route_check --no-write

demo:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.cli demo --rerank

index:
	HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.cli index

test:
	mkdir -p .cache
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m pytest -q --basetemp=.cache/pytest-tmp

fetch:
	$(PY) -m cited_rag.fetch_isap

eval:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.evaluate

.PHONY: calibrate
calibrate:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.calibrate

.PHONY: faithfulness judge-check
faithfulness:
	HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.faithfulness

judge-check:
	$(PY) -m cited_rag.faithfulness --judge-check

.PHONY: faithfulness-estimate
faithfulness-estimate:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.estimate

.PHONY: route-check
route-check:
	$(PY) -m cited_rag.route_check

.PHONY: route-funnel
route-funnel:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.funnel
