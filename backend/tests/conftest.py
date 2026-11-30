import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))          # backend/  -> `app`
sys.path.insert(0, str(ROOT.parent))   # repo root -> `backend.app` (used by ML module paths)
def pytest_sessionfinish(session, exitstatus):
    from sqlalchemy.orm import close_all_sessions
    from app.db.session import engine
    close_all_sessions()
    engine.dispose()
