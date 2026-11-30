"""Metric computation and evaluation plots. All numbers come from held-out data."""
from __future__ import annotations
import numpy as np
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.calibration import calibration_curve

def expected_calibration_error(y, p, bins=10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    ece, n = 0.0, len(y)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi if hi < 1 else p <= hi)
        if m.any():
            ece += m.sum() / n * abs(y[m].mean() - p[m].mean())
    return float(ece)

def classification_metrics(y, p, threshold: float) -> dict:
    y = np.asarray(y).astype(int); p = np.asarray(p)
    pred = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    out = {
        "n": int(len(y)), "positives": int(y.sum()), "prevalence": float(y.mean()),
        "threshold": float(threshold),
        "accuracy": float((pred == y).mean()),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "false_negative_rate": float(fn / (fn + tp)) if (fn + tp) else None,
        "false_positive_rate": float(fp / (fp + tn)) if (fp + tn) else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "brier": float(brier_score_loss(y, p)),
        "ece": expected_calibration_error(y, p),
    }
    if 0 < y.sum() < len(y):  # AUCs undefined with a single class
        out["roc_auc"] = float(roc_auc_score(y, p))
        out["pr_auc"] = float(average_precision_score(y, p))
        out["average_precision"] = out["pr_auc"]
    else:
        out["roc_auc"] = out["pr_auc"] = out["average_precision"] = None
    return out

def best_threshold_f2(y, p) -> float:
    """Threshold maximising F-beta (beta=2): missed floods are costlier than false alarms."""
    y, p = np.asarray(y), np.asarray(p)
    if len(y) == 0 or not np.any(y == 1):
        raise ValueError("F2 requires positive validation examples")
    order = np.argsort(-p, kind="stable")
    y, p = y[order], p[order]
    ends = np.r_[np.flatnonzero(p[:-1] != p[1:]), len(p)-1]
    tp = np.cumsum(y == 1)[ends]
    score = 5 * tp / (4 * np.sum(y == 1) + ends + 1)
    return float(p[ends[np.argmax(score)]])

def make_plots(out_dir, y, p, cm: dict, importances: dict, model_name: str, title: str = "evaluation"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import precision_recall_curve
    bg, fg, ac = "#031B1B", "#E7FFF9", "#00E5C3"
    def style(ax):
        ax.set_facecolor("#092625"); ax.tick_params(colors=fg); ax.title.set_color(fg)
        ax.xaxis.label.set_color(fg); ax.yaxis.label.set_color(fg)
        for s in ax.spines.values(): s.set_color("#1a4a47")
    fig, ax = plt.subplots(2, 2, figsize=(11, 8), facecolor=bg)
    pr, rc, _ = precision_recall_curve(y, p)
    ax[0, 0].plot(rc, pr, color=ac); ax[0, 0].set(title="Precision-recall (test)", xlabel="Recall", ylabel="Precision")
    frac, mean = calibration_curve(y, p, n_bins=10, strategy="quantile")
    ax[0, 1].plot([0, max(mean.max(), frac.max())], [0, max(mean.max(), frac.max())], "--", color="#A6C5C0")
    ax[0, 1].plot(mean, frac, "o-", color=ac); ax[0, 1].set(title="Calibration (test)", xlabel="Predicted", ylabel="Observed")
    m = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
    ax[1, 0].imshow(m, cmap="Greens"); ax[1, 0].set(title="Confusion matrix (test)", xticks=[0, 1], yticks=[0, 1],
        xticklabels=["No flood", "Flood"], yticklabels=["No flood", "Flood"], xlabel="Predicted", ylabel="Actual")
    for (i, j), v in np.ndenumerate(m): ax[1, 0].text(j, i, f"{v:,}", ha="center", va="center", color="#031B1B")
    top = sorted(importances.items(), key=lambda kv: kv[1])[-10:]
    ax[1, 1].barh([k for k, _ in top], [v for _, v in top], color=ac); ax[1, 1].set(title="Permutation importance (val)")
    for a in ax.ravel(): style(a)
    fig.suptitle(f"{model_name} - {title}", color=fg)
    fig.tight_layout(); fig.savefig(f"{out_dir}/evaluation.png", dpi=110, facecolor=bg); plt.close(fig)
