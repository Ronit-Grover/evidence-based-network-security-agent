"""Leakage-aware six-class detector for NetsLab-5GORAN-IDD.

The user-supplied CSV stays outside the repository. Run:
  python -m src.detector train --csv /path/to/Network_Dataset.csv
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import time
import resource
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


LABEL = "attack_category"
CLASSES = ["benign", "bruteforce", "ddos", "dos", "probe", "web"]
CAT = ["proto", "service", "conn_state"]
NUM = [
    "src_port", "dst_port", "duration", "src_bytes", "dst_bytes",
    "missed_bytes", "src_pkts", "src_ip_bytes", "dst_pkts",
    "dst_ip_bytes", "ip_proto", "http_trans_depth", "files_total_bytes",
    "is_GET_mthd", "http_status_error", "is_file_transfered",
]
FEATURES = NUM + CAT
GROUP_COLUMNS = ["src_ip", "dst_ip", "dst_port", "proto"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def frame_groups(df: pd.DataFrame) -> pd.Series:
    return pd.util.hash_pandas_object(df[GROUP_COLUMNS], index=False)


def choose_split(df: pd.DataFrame, candidates: int = 80):
    """Pick group-disjoint partitions by size/class coverage only, before modelling."""
    groups = frame_groups(df)
    counts = df[LABEL].value_counts().reindex(CLASSES, fill_value=0)
    best = None
    for seed in range(candidates):
        trainval, test = next(GroupShuffleSplit(n_splits=1, test_size=.18, random_state=seed).split(df, groups=groups))
        tv = df.iloc[trainval]
        tv_groups = groups.iloc[trainval]
        train_rel, val_rel = next(GroupShuffleSplit(n_splits=1, test_size=.20, random_state=1000 + seed).split(tv, groups=tv_groups))
        train, val = trainval[train_rel], trainval[val_rel]
        parts = [train, val, test]
        class_counts = [df.iloc[idx][LABEL].value_counts().reindex(CLASSES, fill_value=0) for idx in parts]
        if any((c < 100).any() for c in class_counts):
            continue
        if any((c / counts < .04).any() for c in class_counts[1:]):
            continue
        fractions = np.array([len(idx) / len(df) for idx in parts])
        target = np.array([.656, .164, .18])
        size_error = abs(fractions - target).sum()
        class_error = (abs(class_counts[1] / counts - .164).mean()
                       + abs(class_counts[2] / counts - .18).mean())
        score = size_error + 3 * class_error
        if best is None or score < best[0]:
            best = (score, seed, parts)
    if best is None:
        raise RuntimeError("No group-disjoint split with all classes. Review grouping and candidate seeds.")
    _, seed, parts = best
    return seed, parts, groups


def make_pipeline() -> Pipeline:
    preprocessing = ColumnTransformer([
        ("num", SimpleImputer(strategy="median", add_indicator=False), NUM),
        ("cat", Pipeline([
            ("fill", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=True)),
        ]), CAT),
    ])
    model = RandomForestClassifier(
        n_estimators=96, max_depth=18, min_samples_leaf=4,
        max_features="sqrt", class_weight="balanced_subsample",
        random_state=73, n_jobs=3,
    )
    return Pipeline([("preprocess", preprocessing), ("model", model)])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("train", choices=["train"])
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("artifacts/detector"))
    parser.add_argument("--train-cap", type=int, default=25_000)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    df = pd.read_csv(args.csv, low_memory=False)
    expected = set(FEATURES + GROUP_COLUMNS + [LABEL, "uid"])
    if not expected.issubset(df.columns):
        raise ValueError(f"Missing required columns: {sorted(expected - set(df.columns))}")
    df = df[df[LABEL].isin(CLASSES)].copy()
    raw_counts = df[LABEL].value_counts().reindex(CLASSES).to_dict()
    # Remove identical model inputs globally before splitting, including matches
    # from different flow families. Ambiguous inputs are dropped entirely.
    signature = pd.util.hash_pandas_object(df[FEATURES], index=False)
    conflicts = int((df.groupby(signature)[LABEL].nunique() > 1).sum())
    if conflicts:
        ambiguous = signature.isin(df.groupby(signature)[LABEL].nunique().loc[lambda s: s > 1].index)
        df = df.loc[~ambiguous].copy()
        signature = signature.loc[~ambiguous]
    df = df.loc[~signature.duplicated()].copy().reset_index(drop=True)
    assert pd.util.hash_pandas_object(df[FEATURES], index=False).is_unique
    seed, (train_idx, val_idx, test_idx), groups = choose_split(df)
    assert not (set(groups.iloc[train_idx]) & set(groups.iloc[test_idx]))
    assert not (set(groups.iloc[val_idx]) & set(groups.iloc[test_idx]))
    assert not (set(groups.iloc[train_idx]) & set(groups.iloc[val_idx]))
    assert not (set(df.iloc[train_idx].uid) & set(df.iloc[test_idx].uid))
    assert not (set(df.iloc[val_idx].uid) & set(df.iloc[test_idx].uid))

    train_all = df.iloc[train_idx]
    train = pd.concat([
        group.sample(n=min(len(group), args.train_cap), random_state=73)
        for _, group in train_all.groupby(LABEL)
    ])
    preparation_s = time.perf_counter() - started
    model = make_pipeline()
    model.fit(train[FEATURES], train[LABEL])
    fit_s = time.perf_counter() - started - preparation_s
    benign = train_all.loc[train_all[LABEL] == "benign", FEATURES]
    reference = {c: (float(benign[c].median()) if c in NUM else str(benign[c].mode().iloc[0])) for c in FEATURES}
    joblib.dump({"pipeline": model, "reference": reference, "features": FEATURES,
                 "classes": list(model.classes_)}, args.out / "model.joblib", compress=3)

    metrics = {}
    for name, idx in [("validation", val_idx), ("test", test_idx)]:
        part = df.iloc[idx]
        scores = model.predict_proba(part[FEATURES])
        pred = model.classes_[scores.argmax(axis=1)]
        report = classification_report(part[LABEL], pred, labels=CLASSES, output_dict=True, zero_division=0)
        metrics[name] = {
            "count": len(part), "accuracy": accuracy_score(part[LABEL], pred),
            "macro_f1": report["macro avg"]["f1-score"],
            "macro_precision": report["macro avg"]["precision"],
            "macro_recall": report["macro avg"]["recall"],
            "per_class": {c: report[c] for c in CLASSES},
            "confusion_labels": CLASSES,
            "confusion_matrix": confusion_matrix(part[LABEL], pred, labels=CLASSES).tolist(),
        }
        # Store the blind case view separately from evaluator-only labels/scores.
        cases = part[["uid"] + FEATURES].copy()
        cases.insert(0, "case_id", [f"{name}-{i:07d}" for i in range(len(part))])
        cases.to_csv(args.out / f"{name}_cases.csv", index=False)
        labels = pd.DataFrame({"case_id": cases.case_id, "label": part[LABEL].to_numpy(),
                               "prediction": pred})
        for col, score in zip(model.classes_, scores.T):
            labels[f"score_{col}"] = score
        labels.to_csv(args.out / f"{name}_evaluator_only.csv", index=False)

    metadata = {
        "dataset_file": args.csv.name, "sha256": sha256(args.csv),
        "dataset_public_version": "Kaggle API v4, 2025-08-13 update; observed 2026-12-17. Local CSV MD5 matches the published Zenodo Network_Dataset.csv checksum; no separate Kaggle-v4 file checksum was found.",
        "raw_rows": int(sum(raw_counts.values())), "raw_class_counts": raw_counts,
        "post_dedup_rows": len(df), "conflicting_feature_signatures": conflicts,
        "deduplication": "Global identical model-input vectors; all rows of conflicting-label vectors quarantined",
        "split_seed_selected_without_model_scores": seed,
        "group_columns": GROUP_COLUMNS, "excluded_label_derived": [LABEL, "attack_type", "traffic_type"],
        "excluded_identifiers": ["uid", "src_ip", "dst_ip", "history"],
        "split_counts": {name: df.iloc[idx][LABEL].value_counts().reindex(CLASSES, fill_value=0).to_dict()
                         for name, idx in [("train", train_idx), ("validation", val_idx), ("test", test_idx)]},
        "sampled_training_counts": train[LABEL].value_counts().to_dict(),
        "train_cap_per_class": args.train_cap,
        "model": "RandomForestClassifier 96 trees depth<=18 leaf>=4",
        "notes": "No time/capture field in selected CSV; flow-family split is the available leakage control.",
    }
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2))
    (args.out / "metrics.json").write_text(json.dumps(metrics, indent=2))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    resources = {"preparation_s": round(preparation_s, 3), "model_fit_s": round(fit_s, 3),
                 "evaluation_and_output_s": round(time.perf_counter() - started - preparation_s - fit_s, 3),
                 "total_s": round(time.perf_counter() - started, 3),
                 "process_peak_rss_mb": round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 2),
                 "note": "One cold Python process; CSV read, split selection and detector fit are setup costs outside steady-state investigation."}
    (args.out / "training_resources.json").write_text(json.dumps(resources, indent=2))
    print(json.dumps({"metadata": metadata, "metrics": {k: {"accuracy": v["accuracy"], "macro_f1": v["macro_f1"]} for k, v in metrics.items()}}, indent=2))


if __name__ == "__main__":
    main()
