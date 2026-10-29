PYTHON ?= python

.PHONY: help install test lint format check build demo

help:
	@echo "install test lint format check build demo (set PYTHON to your environment interpreter)"

install:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .

format:
	$(PYTHON) -m ruff format .

check: lint test
	$(PYTHON) tools/check_provenance.py

build:
	$(PYTHON) -m build

demo:
	$(PYTHON) -m crossing_lattice demo --out output/demo
