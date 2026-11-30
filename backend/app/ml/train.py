"""Reproducible training pipeline.

Usage (from repo root):
    python -m backend.app.ml.train                       # trains on SYNTHETIC data (clearly labelled)
    python -m backend.app.ml.train --data path/labeled.csv   # real labeled CSV (see docs/dataset_sources.md)

Real CSV schema: time, zone_id, precip_mm, humidity, temp_c, elevation_m, slope_deg, drain_dist_km,
impervious_pct, hist_flood_freq, flood_next_3h (0/1). Hourly, one row per zone per hour.

Validation: chronological split (60/20/20) with a 26 h gap between segments so rolling-window
features and forward-looking labels cannot straddle a boundary. No random shuffling.
"""
from __future__ import annotations
import argparse, json, platform, sys, time, hashlib
from datetime import datetime, timezone
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .evaluate import best_threshold_f2, classification_metrics, make_plots
from .features import FEATURE_COLUMNS, add_rainfall_features, feature_report
from .synthetic import add_labels, simulate

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "ml" / "artifacts"
REPORTS = ROOT / "ml" / "reports"
TARGET = "flood_next_3h"
GAP_HOURS = 26

from .estimators import SingleFeature

def chrono_split(df: pd.DataFrame):
    times = np.sort(df["time"].unique())
    a, b = times[int(len(times) * 0.6)], times[int(len(times) * 0.8)]
    gap = np.timedelta64(GAP_HOURS, "h")
    return (df[df["time"] < a - gap], df[(df["time"] >= a) & (df["time"] < b - gap)], df[df["time"] >= b])

def candidates(use_xgboost=False):
    try:
        if not use_xgboost: raise ImportError("Histogram boosting requested")
        from xgboost import XGBClassifier
        gb = ("XGBoost", XGBClassifier(n_estimators=300, max_depth=5, learning_rate=0.05, subsample=0.8,
                                       eval_metric="logloss", n_jobs=-1, random_state=0))
    except ImportError:
        gb = ("HistGradientBoosting",
              HistGradientBoostingClassifier(max_depth=5, learning_rate=0.06, max_iter=250, random_state=0))
    return [
        ("Baseline: rain_6h only", SingleFeature(LogisticRegression(max_iter=500), ["rain_6h"])),
        ("Logistic Regression", make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))),
        ("Random Forest", RandomForestClassifier(n_estimators=120, max_depth=12, min_samples_leaf=30,
                                                  n_jobs=-1, random_state=0)),
        gb,
    ]

def main(argv=None):
    global ARTIFACTS, REPORTS
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="Labeled CSV. Omit to train on SYNTHETIC data.")
    ap.add_argument("--years", type=int, default=3)
    ap.add_argument("--meta", help="Sidecar JSON from build_training_data.py (default: <data>.meta.json)")
    ap.add_argument("--out", help="Write artifacts/reports under this folder instead of ml/ (dry runs)")
    ap.add_argument("--xgboost", action="store_true", help="Use XGBoost instead of the reproducible histogram boosting default")
    args = ap.parse_args(argv)
    if args.out: ARTIFACTS, REPORTS = Path(args.out) / "artifacts", Path(args.out) / "reports"
    ARTIFACTS.mkdir(parents=True, exist_ok=True); REPORTS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    if args.data:
        raw = pd.read_csv(args.data, parse_dates=["time"]); source = str(args.data)
        mp = Path(args.meta) if args.meta else Path(args.data).with_suffix(".meta.json")
        meta = json.loads(mp.read_text()) if mp.exists() else {}
        data_kind = meta.get("data_kind", "unverified_csv"); label_kind = meta.get("label_kind", "user_supplied")
        if label_kind == "flood_events" or data_kind == "real_flood_events":
            preflight = meta.get('input_preflight') or {}
            if (meta.get('history_cutoff') is None or meta.get('observation_coverage') is not True
                or meta.get('source_review_asserted') is not True
                or preflight.get('status') != 'STRUCTURAL_CHECKS_PASS_SOURCE_REVIEW_REQUIRED'
                or preflight.get('checks', {}).get('overlapping_zone_pairs') != 0
                or label_kind != 'flood_events' or data_kind != 'real_flood_events'):
                sys.exit('Rebuild flood-event data with reviewed GIS inputs, observation coverage and a pre-training history cutoff.')
    else:
        raw = add_labels(simulate(years=args.years)); data_kind = "synthetic"; label_kind = "synthetic_rule"; meta = {}
        source = "backend/app/ml/synthetic.py (simulated rainfall + rule-derived labels)"
    df = add_rainfall_features(raw)
    miss = feature_report(df)
    df = df.dropna(subset=FEATURE_COLUMNS + [TARGET])  # warm-up rows dropped, never imputed
    if not df[TARGET].isin([0, 1]).all():
        sys.exit("Training labels must be exactly 0 or 1; unknown labels must remain blank.")
    df[TARGET] = df[TARGET].astype(int)
    train, val, test = chrono_split(df)
    for name, part in (("train", train), ("val", val), ("test", test)):
        if part[TARGET].sum() < 20 or (part[TARGET] == 0).sum() < 20:
            sys.exit(f"{name} split has fewer than 20 examples of one class; more verified labels are needed.")
    print(f"rows train/val/test = {len(train):,}/{len(val):,}/{len(test):,}; "
          f"positives = {train[TARGET].sum()}/{val[TARGET].sum()}/{test[TARGET].sum()}")

    results, fitted = [], {}
    for name, est in candidates(args.xgboost):
        est.fit(train[FEATURE_COLUMNS], train[TARGET])
        pv = est.predict_proba(val[FEATURE_COLUMNS])[:, 1]
        m = classification_metrics(val[TARGET], pv, best_threshold_f2(val[TARGET].values, pv))
        results.append({"model": name, "val_pr_auc": m["pr_auc"], "val_roc_auc": m["roc_auc"],
                        "val_f1": m["f1"], "val_recall": m["recall"], "val_brier": m["brier"]})
        fitted[name] = est
        print(f"  {name:45s} val PR-AUC={m['pr_auc']:.3f} ROC-AUC={m['roc_auc']:.3f} recall={m['recall']:.3f}")
    best = max(results, key=lambda r: r["val_pr_auc"])["model"]
    est = fitted[best]

    # Probability calibration: isotonic regression fitted on the VALIDATION split only.
    pv = est.predict_proba(val[FEATURE_COLUMNS])[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(pv, val[TARGET])
    pv_cal = iso.predict(pv)
    threshold = best_threshold_f2(val[TARGET].values, pv_cal)

    pt_raw = est.predict_proba(test[FEATURE_COLUMNS])[:, 1]
    pt = iso.predict(pt_raw)
    test_metrics = classification_metrics(test[TARGET], pt, threshold)
    raw_cal = classification_metrics(test[TARGET], pt_raw, 0.5)
    # test-set model comparison (reported for transparency; selection used validation only)
    test_compare = []
    for name, e in fitted.items():
        p = e.predict_proba(test[FEATURE_COLUMNS])[:, 1]
        mm = classification_metrics(test[TARGET], p, best_threshold_f2(val[TARGET].values, e.predict_proba(val[FEATURE_COLUMNS])[:, 1]))
        test_compare.append({"model": name, "pr_auc": mm["pr_auc"], "roc_auc": mm["roc_auc"], "recall": mm["recall"],
                             "precision": mm["precision"], "f1": mm["f1"], "brier_uncalibrated": mm["brier"]})

    per_zone = []
    for zid, part in test.assign(p=pt).groupby("zone_id"):
        if part[TARGET].sum() == 0:
            per_zone.append({"zone_id": int(zid), "positives": 0, "note": "no positives in test split"}); continue
        mz = classification_metrics(part[TARGET], part["p"], threshold)
        per_zone.append({"zone_id": int(zid), "positives": mz["positives"], "recall": mz["recall"],
                         "precision": mz["precision"], "false_negative_rate": mz["false_negative_rate"]})

    vs = val.sample(min(15000, len(val)), random_state=0)
    pi = permutation_importance(est, vs[FEATURE_COLUMNS], vs[TARGET], scoring="average_precision",
                                n_repeats=3, random_state=0, n_jobs=1)
    importances = {c: float(v) for c, v in zip(FEATURE_COLUMNS, pi.importances_mean)}
    make_plots(REPORTS, test[TARGET].values, pt, test_metrics["confusion_matrix"], importances, best, "SYNTHETIC data evaluation" if data_kind == "synthetic" else f"held-out test ({label_kind})")

    version = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    metadata = {
        "version": version, "model_name": best, "trained_at": datetime.now(timezone.utc).isoformat(),
        "data_kind": data_kind, "data_source": source,
        "experimental": True,  # no operational validation/approval yet
        "pr_metric": "average_precision",
        "risk_bands": "Unvalidated communication bands; independent of F2 classification and weather notification rules.",
        "feature_note": "precip_mm and rain_1h are identical by construction; retained for backward compatibility with the existing model schema. Ablation required before changing the active schema.",
        "target": meta.get("target_description", "flood/waterlogging event within next 3 hours (binary)"),
        "label_kind": label_kind, "label_notes": meta.get("notes"), "training_data_meta": meta,
        "features": FEATURE_COLUMNS, "missing_fraction_before_dropna": miss,
        "split": {"method": "chronological 60/20/20 with 26h gaps", "train_rows": len(train), "val_rows": len(val),
                  "test_rows": len(test), "train_start": str(train.time.min()), "test_end": str(test.time.max())},
        "class_balance": {"train_prevalence": float(train[TARGET].mean()), "val_prevalence": float(val[TARGET].mean()),
                          "test_prevalence": float(test[TARGET].mean())},
        "threshold": threshold, "threshold_rule": "maximise F2 on validation (calibrated probabilities)",
        "calibration": "isotonic regression fitted on validation split",
        "metrics_test": test_metrics, "uncalibrated_test_brier": raw_cal["brier"], "uncalibrated_test_ece": raw_cal["ece"],
        "model_comparison_validation": results, "model_comparison_test": test_compare,
        "per_zone_test": per_zone, "permutation_importance_val": importances,
        "feature_medians": {c: float(train[c].median()) for c in FEATURE_COLUMNS},
        "environment": {"python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__, "scikit-learn": __import__("sklearn").__version__, "joblib": joblib.__version__},
        "train_seconds": round(time.time() - t0, 1),
    }
    joblib.dump({"model": est, "calibrator": iso, "features": FEATURE_COLUMNS, "threshold": threshold,
                 "metadata": metadata}, ARTIFACTS / f"flood_model_{version}.joblib")
    (REPORTS / f"metrics_{version}.json").write_text(json.dumps(metadata, indent=2, default=str))
    (REPORTS / "metrics_latest.json").write_text(json.dumps(metadata, indent=2, default=str))
    pointer = ARTIFACTS / "latest.json.tmp"
    digest = hashlib.sha256((ARTIFACTS / f"flood_model_{version}.joblib").read_bytes()).hexdigest()
    pointer.write_text(json.dumps({"file": f"flood_model_{version}.joblib", "version": version, "sha256": digest}))
    pointer.replace(ARTIFACTS / "latest.json")
    print(f"\nselected: {best}  (validation PR-AUC)\ntest: {json.dumps({k: test_metrics[k] for k in ['precision','recall','f1','roc_auc','pr_auc','brier','ece','false_negative_rate']}, indent=2)}")
    print(f"confusion: {test_metrics['confusion_matrix']}\nsaved version {version}")

if __name__ == "__main__":
    main()
