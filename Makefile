.PHONY: install dev lint format test clean

install:        ## install the package
	pip install -e .

dev:            ## install with dev extras
	pip install -e ".[dev]"

lint:           ## lint with ruff
	ruff check carbon_budget scripts

format:         ## auto-format with ruff
	ruff format carbon_budget scripts

test:           ## run tests
	pytest

clean:          ## remove python caches
	rm -rf **/__pycache__ .pytest_cache .ruff_cache build dist *.egg-info
