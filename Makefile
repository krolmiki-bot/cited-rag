PYTHON ?= python3.11
VENV := .venv
PY := $(VENV)/bin/python
export HF_HOME := $(CURDIR)/.cache/huggingface
export HF_HUB_DISABLE_TELEMETRY := 1
export HF_HUB_DISABLE_IMPLICIT_TOKEN := 1
export TOKENIZERS_PARALLELISM := false
export PIP_CACHE_DIR := $(CURDIR)/.cache/pip

.PHONY: setup demo test index fetch
setup:
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install -r requirements.txt

demo:
	env -u ANTHROPIC_API_KEY $(PY) -m cited_rag.cli demo

index:
	$(PY) -m cited_rag.cli index

test:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m pytest -q --basetemp=.cache/pytest-tmp

fetch:
	$(PY) -m cited_rag.fetch_isap
