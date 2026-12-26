# Fresh-clone / Docker verification (Windows)
```powershell
git clone https://github.com/raskar-pratik/driftguard-ai-dev.git; cd driftguard-ai-dev
docker compose up --build -d
curl http://127.0.0.1:8000/health
# open http://127.0.0.1:8501
docker compose restart; curl http://127.0.0.1:8000/health; docker compose down
```
CI manual action: GitHub repo → Add file → .github/workflows/ci.yml (content in repo docs/CI_WORKFLOW.md if present) — Muse GitHub App lacks Workflows permission.
