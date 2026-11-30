# Convenience targets (Linux/macOS/WSL). Windows users: see scripts/*.ps1
.PHONY: setup train db api web test up
setup:  ; cd backend && python -m venv .venv && .venv/bin/pip install -r requirements.txt && cd ../frontend && npm install
train:  ; python scripts/train_model.py
db:     ; cd backend && python -m app.db.init_db
api:    ; cd backend && uvicorn app.main:app --reload --port 8000
web:    ; cd frontend && npm run dev
test:   ; cd backend && python -m pytest -q && cd ../frontend && npm test
up:     ; docker compose up --build
