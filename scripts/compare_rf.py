"""Isolated Random Forest comparison on the original group-disjoint validation split.

This experiment does not fit or score on the original test partition and does
not replace the deployed detector. Split selection reuses its class counts.
Use validation results to choose a candidate for a separate audit.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from src.detector import CLASSES, FEATURES, LABEL, choose_split, make_pipeline


CONFIGS = [
    {"name": "baseline_reproduction", "cap": 25_000, "benign_cap": 25_000,
     "params": {}},
    {"name": "full_benign", "cap": 25_000, "benign_cap": None,
     "params": {}},
    {"name": "deeper_forest", "cap": 25_000, "benign_cap": 25_000,
     "params": {"model__max_depth": 24, "model__min_samples_leaf": 2}},
    {"name": "smoother_forest", "cap": 25_000, "benign_cap": 25_000,
     "params": {"model__max_depth": 14, "model__min_samples_leaf": 8}},
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("artifacts/rf_experiments"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.csv, low_memory=False)
    df = df[df[LABEL].isin(CLASSES)].copy()
    signature = pd.util.hash_pandas_object(df[FEATURES], index=False)
    conflicts = df.groupby(signature)[LABEL].nunique()
    ambiguous = signature.isin(conflicts[conflicts > 1].index)
    df = df.loc[~ambiguous].copy()
    signature = signature.loc[~ambiguous]
    df = df.loc[~signature.duplicated()].copy().reset_index(drop=True)
    seed, (train_idx, val_idx, _test_idx), _groups = choose_split(df)
    if seed != 50 or len(val_idx) != 226_511:
        raise RuntimeError("Original partition changed; refusing incomparable experiment")
    train_all = df.iloc[train_idx]
    validation = df.iloc[val_idx]
    baseline = json.loads(Path("artifacts/detector/metrics.json").read_text())["validation"]
    results = {"split_seed": seed, "validation_rows": len(validation),
               "original_validation": {"accuracy": baseline["accuracy"],
                                       "macro_f1": baseline["macro_f1"]},
               "test_evaluated": False, "candidates": []}

    for cfg in CONFIGS:
        batches = []
        for label, group in train_all.groupby(LABEL):
            cap = cfg["benign_cap"] if label == "benign" else cfg["cap"]
            batches.append(group if cap is None else
                           group.sample(n=min(len(group), cap), random_state=73))
        train = pd.concat(batches)
        pipeline = make_pipeline()
        if cfg["params"]:
            pipeline.set_params(**cfg["params"])
        started = time.perf_counter()
        pipeline.fit(train[FEATURES], train[LABEL])
        scores = pipeline.predict_proba(validation[FEATURES])
        prediction = pipeline.classes_[np.argmax(scores, axis=1)]
        report = classification_report(validation[LABEL], prediction, labels=CLASSES,
                                       output_dict=True, zero_division=0)
        result = {"name": cfg["name"], "training_rows": len(train),
                  "training_class_counts": train[LABEL].value_counts().to_dict(),
                  "parameters": cfg["params"], "elapsed_s": round(time.perf_counter()-started, 2),
                  "accuracy": accuracy_score(validation[LABEL], prediction),
                  "macro_f1": report["macro avg"]["f1-score"],
                  "per_class_f1": {label: report[label]["f1-score"] for label in CLASSES},
                  "per_class_recall": {label: report[label]["recall"] for label in CLASSES},
                  "confusion_matrix": confusion_matrix(validation[LABEL], prediction,
                                                        labels=CLASSES).tolist()}
        results["candidates"].append(result)
        args.out.joinpath("validation_comparison.json").write_text(json.dumps(results, indent=2))
        print(json.dumps({k: result[k] for k in
                          ["name", "training_rows", "elapsed_s", "accuracy", "macro_f1",
                           "per_class_f1"]}), flush=True)


if __name__ == "__main__":
    main()
