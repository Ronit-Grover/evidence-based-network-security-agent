"""One locked validation-selected RF candidate on the original held-out test.

The original deployed detector and its blind-case file remain untouched.
This is a post-hoc exploratory comparison because baseline test errors were
already inspected when the candidate was designed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from src.detector import CLASSES, FEATURES, LABEL, NUM, choose_split, make_pipeline


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("artifacts/rf_experiments"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    experiment = json.loads((args.out / "validation_comparison.json").read_text())
    ranked = sorted(experiment["candidates"], key=lambda c: c["macro_f1"], reverse=True)
    if ranked[0]["name"] != "deeper_forest":
        raise RuntimeError("The locked candidate is no longer the top validation model")

    df = pd.read_csv(args.csv, low_memory=False)
    df = df[df[LABEL].isin(CLASSES)].copy()
    signature = pd.util.hash_pandas_object(df[FEATURES], index=False)
    conflicts = df.groupby(signature)[LABEL].nunique()
    ambiguous = signature.isin(conflicts[conflicts > 1].index)
    df = df.loc[~ambiguous].copy()
    signature = signature.loc[~ambiguous]
    df = df.loc[~signature.duplicated()].copy().reset_index(drop=True)
    seed, (train_idx, val_idx, test_idx), _ = choose_split(df)
    if seed != experiment["split_seed"] or len(val_idx) != experiment["validation_rows"]:
        raise RuntimeError("Original split changed")
    train_all = df.iloc[train_idx]
    train = pd.concat([group.sample(n=min(len(group), 25_000), random_state=73)
                       for _, group in train_all.groupby(LABEL)])
    model = make_pipeline().set_params(model__max_depth=24, model__min_samples_leaf=2)
    started = time.perf_counter()
    model.fit(train[FEATURES], train[LABEL])
    part = df.iloc[test_idx]
    original_cases = pd.read_csv("artifacts/detector/test_cases.csv", usecols=["uid"])
    if len(part) != len(original_cases) or not np.array_equal(part.uid.to_numpy(),
                                                              original_cases.uid.to_numpy()):
        raise RuntimeError("Held-out case order changed")
    scores = model.predict_proba(part[FEATURES])
    prediction = model.classes_[scores.argmax(axis=1)]
    report = classification_report(part[LABEL], prediction, labels=CLASSES,
                                   output_dict=True, zero_division=0)
    result = {"candidate": "deeper_forest", "exploratory_post_hoc": True,
              "training_rows": len(train), "test_rows": len(part),
              "fit_and_test_s": round(time.perf_counter() - started, 2),
              "accuracy": accuracy_score(part[LABEL], prediction),
              "macro_f1": report["macro avg"]["f1-score"],
              "per_class": {label: report[label] for label in CLASSES},
              "confusion_labels": CLASSES,
              "confusion_matrix": confusion_matrix(part[LABEL], prediction,
                                                    labels=CLASSES).tolist()}
    (args.out / "candidate_test_metrics.json").write_text(json.dumps(result, indent=2))
    benign = train_all.loc[train_all[LABEL] == "benign", FEATURES]
    reference = {col: (float(benign[col].median()) if col in NUM else
                       str(benign[col].mode().iloc[0])) for col in FEATURES}
    joblib.dump({"pipeline": model, "reference": reference, "features": FEATURES,
                 "classes": list(model.classes_)}, args.out / "candidate_model.joblib", compress=3)
    print(json.dumps({"accuracy": result["accuracy"], "macro_f1": result["macro_f1"],
                      "benign_f1": result["per_class"]["benign"]["f1-score"],
                      "bruteforce_f1": result["per_class"]["bruteforce"]["f1-score"],
                      "benign_as_bruteforce": result["confusion_matrix"][0][1],
                      "bruteforce_as_probe": result["confusion_matrix"][1][4]}))


if __name__ == "__main__":
    main()
