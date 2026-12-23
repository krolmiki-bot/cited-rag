PYTHON ?= python3.11
VENV := .venv
PY := $(VENV)/bin/python
export HF_HOME ?= $(CURDIR)/.cache/huggingface
export HF_HUB_DISABLE_TELEMETRY := 1
export HF_HUB_DISABLE_IMPLICIT_TOKEN := 1
export TOKENIZERS_PARALLELISM := false
export PIP_CACHE_DIR := $(CURDIR)/.cache/pip

.PHONY: setup quickstart demo ask test index fetch eval
setup:
	rm -f $(VENV)/.setup-complete
	$(PYTHON) -m venv $(VENV)
ifeq ($(shell uname -s)-$(shell uname -m),Linux-x86_64)
	$(PY) -m pip install "$$(sed -n '/^torch==/p' requirements.txt)" --index-url https://download.pytorch.org/whl/cpu
endif
	$(PY) -m pip install -r requirements.txt
	$(PY) -m cited_rag.rerank
	touch "$$HF_HOME/.cited-rag-models-ready" $(VENV)/.setup-complete

define ensure_setup
@if [ ! -x "$(PY)" ] || [ ! -f "$(VENV)/.setup-complete" ] || \
    [ ! -f "$$HF_HOME/.cited-rag-models-ready" ]; then $(MAKE) setup; fi
endef

# The demo builds the index on first use and reuses it on later runs.
quickstart:
	$(ensure_setup)
	$(MAKE) demo
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.route_check --no-write

demo:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.cli demo --rerank

# Pass the question as data without expanding literal dollar signs in Make or the shell.
unexport Q
ask: export CITED_RAG_QUESTION := $(value Q)
ask:
	@case "$$CITED_RAG_QUESTION" in \
	    *[![:space:]]*) ;; \
	    *) printf '%s\n' 'Usage: make ask Q="<question in Polish>"' >&2; exit 2 ;; \
	esac
	@if [ $${#CITED_RAG_QUESTION} -gt 1000 ]; then printf '%s\n' 'Question too long: keep Q under 1000 characters.' >&2; exit 2; fi
	$(ensure_setup)
	@env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) -m cited_rag.cli ask --rerank --retrieval-only -- "$$CITED_RAG_QUESTION"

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

.PHONY: rerank-study
rerank-study:
	env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $(PY) scripts/rerank_study.py dev
