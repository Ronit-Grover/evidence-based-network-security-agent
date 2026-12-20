"""Validation-only experiment with Zeek history-derived flow features.

The original 19-feature duplicate filter and partition are preserved. Raw
history is converted to compact packet-direction/state counts; labels and
filenames are never included as model inputs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.detector import CAT, CLASSES, FEATURES, LABEL, NUM, choose_split


CHARS = "SDdFfRrTtHh"
HISTORY_NUM = ["history_length", "history_missing"] + ["history_" + c for c in CHARS]


def add_history(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame[FEATURES + ["history"]].copy()
    raw = frame.pop("history").fillna("-").astype(str)
    frame["history_length"] = raw.str.len().astype("int16")
    frame["history_missing"] = raw.eq("-").astype("int8")
    for letter in CHARS:
        frame["history_" + letter] = raw.str.count(letter).astype("int16")
    return frame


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
    seed, (train_idx, val_idx, _test_idx), _ = choose_split(df)
    if seed != 50 or len(val_idx) != 226_511:
        raise RuntimeError("Original partition changed")
    train_all = df.iloc[train_idx]
    sampled = pd.concat([group.sample(n=min(len(group), 25_000), random_state=73)
                         for _, group in train_all.groupby(LABEL)])
    validation = df.iloc[val_idx]
    train_x = add_history(sampled)
    val_x = add_history(validation)
    preprocessing = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), NUM + HISTORY_NUM),
        ("cat", Pipeline([
            ("fill", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=True)),
        ]), CAT),
    ])
    model = Pipeline([("preprocess", preprocessing),
                      ("model", RandomForestClassifier(n_estimators=96,
                               max_depth=24, min_samples_leaf=2,
                               max_features="sqrt", class_weight="balanced_subsample",
                               random_state=73, n_jobs=3))])
    started = time.perf_counter()
    model.fit(train_x, sampled[LABEL])
    scores = model.predict_proba(val_x)
    prediction = model.classes_[scores.argmax(axis=1)]
    report = classification_report(validation[LABEL], prediction, labels=CLASSES,
                                   output_dict=True, zero_division=0)
    result = {"name": "deeper_rf_with_zeek_history_counts", "test_evaluated": False,
              "original_split_seed": seed, "train_rows": len(sampled),
              "validation_rows": len(validation), "features": NUM + HISTORY_NUM + CAT,
              "fit_and_evaluation_s": round(time.perf_counter()-started, 2),
              "accuracy": accuracy_score(validation[LABEL], prediction),
              "macro_f1": report["macro avg"]["f1-score"],
              "per_class": {label: report[label] for label in CLASSES},
              "confusion_labels": CLASSES,
              "confusion_matrix": confusion_matrix(validation[LABEL], prediction,
                                                    labels=CLASSES).tolist()}
    (args.out / "history_validation.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({"accuracy": result["accuracy"], "macro_f1": result["macro_f1"],
                      "benign_f1": result["per_class"]["benign"]["f1-score"],
                      "bruteforce_f1": result["per_class"]["bruteforce"]["f1-score"]}))


if __name__ == "__main__":
    main()
