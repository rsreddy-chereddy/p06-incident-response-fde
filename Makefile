.PHONY: install test build

install:
	pip install -e "libs/aicommon[all]"
	pip install -r requirements.txt

test:
	python -m pytest -q libs/aicommon/tests
	PYTHONPATH=. python -m pytest -q tests

build:
	docker build -t p06:latest .
