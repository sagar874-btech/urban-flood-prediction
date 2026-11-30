"""Train the flood model. Usage: python scripts/train_model.py [--data labeled.csv] [--years 3]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.ml.train import main
main(sys.argv[1:])
