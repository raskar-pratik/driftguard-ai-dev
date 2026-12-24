setup:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.lock.txt
test:
	.venv/bin/python -m pytest -q
lint:
	.venv/bin/ruff check src tests
serve:
	.venv/bin/python -m uvicorn driftguard.serve.app:app --app-dir src --port 8000
