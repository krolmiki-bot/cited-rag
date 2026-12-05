PYTHON ?= python3.11
VENV := .venv
PY := $(VENV)/bin/python
export HF_HOME ?= $(CURDIR)/.cache/huggingface
export HF_HUB_DISABLE_TELEMETRY := 1
export HF_HUB_DISABLE_IMPLICIT_TOKEN := 1
export TOKENIZERS_PARALLELISM := false
export PIP_CACHE_DIR := $(CURDIR)/.cache/pip

.PHONY: setup demo test index fetch eval
setup:
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install -r requirements.txt
	$(PY) -m cited_rag.rerank

demo:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.cli demo --rerank

index:
	HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.cli index

test:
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
