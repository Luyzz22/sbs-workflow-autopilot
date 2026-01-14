.PHONY: help pycompile test lint fmt

help:
	@echo "Targets: pycompile | test | lint | fmt"

pycompile:
	PYTHONPATH=services/api-gateway python -m py_compile \
	  services/api-gateway/app/main.py \
	  services/api-gateway/app/steps/router.py \
	  services/api-gateway/app/workflows/router.py \
	  services/api-gateway/app/workflows/runner.py

test:
	PYTHONPATH=services/api-gateway pytest -q

lint:
	ruff check services/api-gateway

fmt:
	ruff format services/api-gateway
