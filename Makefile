PY := .venv/bin/python
MODE ?= synthetic
OUTPUT ?= experiments/generated/release.json

setup:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.lock.txt

data:
	PYTHONPATH=src $(PY) -c 'from driftguard.pipeline.release import load_real; from pathlib import Path; print("Synthetic mode: no data download") if "$(MODE)" == "synthetic" else print({k:len(v) for k,v in load_real(Path("data/raw/train_transaction.csv"),Path("data/split_manifest.json"))[0].items()})'

train:
	PYTHONPATH=src $(PY) -m driftguard.pipeline.release --mode $(MODE) --output $(OUTPUT)

eval:
	$(PY) -c 'import json; d=json.load(open("$(OUTPUT)")); print(json.dumps({"scope":d["scope"],"model_summary":d["model_summary"],"runs":len(d["runs"])},indent=2))'

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check src tests dashboard

serve:
	$(PY) -m uvicorn driftguard.serve.app:app --app-dir src --port 8000
