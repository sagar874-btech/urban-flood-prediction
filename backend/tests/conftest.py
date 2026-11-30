import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))          # backend/  -> `app`
sys.path.insert(0, str(ROOT.parent))   # repo root -> `backend.app` (used by ML module paths)
