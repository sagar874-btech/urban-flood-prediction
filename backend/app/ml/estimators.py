"""Stable import path for serialized custom estimators."""
import numpy as np

class SingleFeature:
    """Wrap an estimator so it sees only selected columns (used for the rain_6h baseline)."""
    def __init__(self, est, cols): self.est, self.cols = est, cols
    def fit(self, X, y): self.est.fit(X[self.cols], y); return self
    def predict_proba(self, X): return self.est.predict_proba(X[self.cols])
    classes_ = np.array([0, 1])

