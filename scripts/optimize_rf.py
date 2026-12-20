"""Compare RF training sizes and class weights without changing the deployed detector.

The previously chosen group split and 19 input features are retained. Candidate
selection uses validation macro F1 (accuracy as tie-breaker); the original test
is evaluated once after the choice is locked. That evaluation is exploratory,
since the original test has already been inspected in earlier work.
"""
from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit

from src.detector import CLASSES, FEATURES, GROUP_COLUMNS, LABEL, NUM, frame_groups, make_pipeline, sha256


# All configurations are specified before running the study. The original
# deeper candidate is reproduced as a control. No test-driven parameter choices.
CONFIGS = [
    dict(name="deep25_control", cap=25_000, weight="balanced_subsample", depth=24, leaf=2, features="sqrt"),
    dict(name="rf75_balanced", cap=75_000, weight="balanced_subsample", depth=28, leaf=2, features="sqrt"),
    dict(name="rf75_natural", cap=75_000, weight=None, depth=28, leaf=2, features="sqrt"),
    dict(name="rf150_mild_balance", cap=150_000, weight="inverse_sqrt", depth=28, leaf=2, features="sqrt"),
    dict(name="rf_full_mild_balance", cap=None, weight="inverse_sqrt", depth=28, leaf=2, features="sqrt"),
    dict(name="rf_full_natural", cap=None, weight=None, depth=28, leaf=2, features="sqrt"),
    dict(name="rf75_more_features", cap=75_000, weight="inverse_sqrt", depth=30, leaf=2, features=0.5),
]


def partition(df):
    """Reconstruct the frozen seed-50 partition; do not search for a new split."""
    groups = frame_groups(df)
    trainval, test = next(GroupShuffleSplit(n_splits=1, test_size=.18, random_state=50).split(df, groups=groups))
    train_rel, val_rel = next(GroupShuffleSplit(n_splits=1, test_size=.20, random_state=1050).split(df.iloc[trainval], groups=groups.iloc[trainval]))
    train, val = trainval[train_rel], trainval[val_rel]
    sets = [set(groups.iloc[idx]) for idx in (train, val, test)]
    assert not (sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])
    return train, val, test


def measure(model, part, name):
    start = time.perf_counter()
    scores = model.predict_proba(part[FEATURES])
    pred = model.classes_[scores.argmax(axis=1)]
    elapsed = time.perf_counter() - start
    report = classification_report(part[LABEL], pred, labels=CLASSES, output_dict=True, zero_division=0)
    cm = confusion_matrix(part[LABEL], pred, labels=CLASSES)
    result = dict(name=name, rows=len(part), accuracy=accuracy_score(part[LABEL], pred),
                  macro_f1=report["macro avg"]["f1-score"], macro_precision=report["macro avg"]["precision"],
                  macro_recall=report["macro avg"]["recall"], per_class={c: report[c] for c in CLASSES},
                  confusion_labels=CLASSES, confusion_matrix=cm.tolist(),
                  benign_false_positive_rate=float(1-cm[0,0]/cm[0].sum()), inference_s=round(elapsed,3))
    return result, pred, scores


def verify_cases(part, name, original):
    # Compare the exact ordered inputs, not only UIDs (which are not globally unique).
    cases = pd.read_csv(original / f"{name}_cases.csv", usecols=["case_id", "uid"] + FEATURES, low_memory=False)
    pd.testing.assert_frame_equal(part[["uid"]+FEATURES].reset_index(drop=True),
                                  cases[["uid"]+FEATURES], check_dtype=False, check_exact=False,
                                  rtol=1e-12, atol=1e-12)
    return cases.case_id


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("artifacts/rf_optimization"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    original = Path("artifacts/detector")
    meta = json.loads((original / "metadata.json").read_text())
    assert sha256(args.csv) == meta["sha256"]
    df = pd.read_csv(args.csv, usecols=list(dict.fromkeys(FEATURES+GROUP_COLUMNS+[LABEL, "uid"])), low_memory=False)
    df = df[df[LABEL].isin(CLASSES)].copy()
    sig = pd.util.hash_pandas_object(df[FEATURES], index=False)
    conflicts = df.groupby(sig)[LABEL].nunique()
    mask = ~sig.isin(conflicts[conflicts > 1].index)
    df = df.loc[mask].copy()
    sig = sig.loc[mask]
    df = df.loc[~sig.duplicated()].reset_index(drop=True)
    train_idx, val_idx, test_idx = partition(df)
    assert [len(i) for i in (train_idx, val_idx, test_idx)] == [922_847, 226_511, 309_988]
    train, val = df.iloc[train_idx].copy(), df.iloc[val_idx].copy()
    train_val_uid_overlap = len(set(train.uid) & set(val.uid))
    val_ids = verify_cases(val, "validation", original)
    del val_ids
    study = {"selection_rule": "highest validation macro F1, then accuracy; evaluate original test once after lock",
             "split_seed": 50, "training_partition_rows": len(train), "validation_rows": len(val),
             "features": FEATURES, "timestamp_features": False, "test_previously_inspected": True,
             "train_validation_uid_overlap_count": train_val_uid_overlap,
             "configs": CONFIGS, "candidates": []}
    report_path = args.out / "study.json"
    best_key = (-1., -1.)
    best = None
    model_path = args.out / "selected_model.joblib"
    benign = train.loc[train[LABEL] == "benign", FEATURES]
    reference = {c: (float(benign[c].median()) if c in NUM else str(benign[c].mode().iloc[0])) for c in FEATURES}
    del benign

    for cfg in CONFIGS:
        cap = cfg["cap"]
        sampled = train if cap is None else pd.concat([g.sample(n=min(len(g),cap), random_state=73)
                                                      for _,g in train.groupby(LABEL)])
        counts = sampled[LABEL].value_counts()
        weight = cfg["weight"]
        if weight == "inverse_sqrt":
            weight = {c: float(np.sqrt(len(sampled)/(len(CLASSES)*counts[c]))) for c in CLASSES}
        model = make_pipeline().set_params(model__max_depth=cfg["depth"], model__min_samples_leaf=cfg["leaf"],
                                          model__max_features=cfg["features"], model__class_weight=weight)
        print(f"Fitting {cfg['name']} on {len(sampled):,} flows", flush=True)
        start = time.perf_counter()
        model.fit(sampled[FEATURES], sampled[LABEL])
        fit_s = time.perf_counter()-start
        result, _, _ = measure(model, val, cfg["name"])
        result.update(training_rows=len(sampled), training_class_counts=counts.to_dict(),
                      fit_s=round(fit_s,3), actual_weight=weight)
        study["candidates"].append(result)
        key = (result["macro_f1"], result["accuracy"])
        if key > best_key:
            best_key, best = key, cfg["name"]
            joblib.dump({"pipeline": model, "reference": reference, "features": FEATURES,
                         "classes": list(model.classes_)}, model_path, compress=3)
        report_path.write_text(json.dumps(study, indent=2))
        print(json.dumps({"name": cfg["name"], "accuracy": result["accuracy"], "macro_f1": result["macro_f1"],
                          "benign_f1": result["per_class"]["benign"]["f1-score"],
                          "bruteforce_f1": result["per_class"]["bruteforce"]["f1-score"],
                          "fit_s": result["fit_s"]}), flush=True)
        del model, sampled

    study["locked_candidate"] = best
    study["locked_validation_macro_f1"] = best_key[0]
    report_path.write_text(json.dumps(study, indent=2))
    print(f"Locked {best}; scoring the previously inspected test partition once.", flush=True)
    model = joblib.load(model_path)["pipeline"]
    test = df.iloc[test_idx]
    assert not (set(train.uid) & set(test.uid) or set(val.uid) & set(test.uid))
    ids = verify_cases(test, "test", original)
    test_result, pred, scores = measure(model, test, best)
    test_result["exploratory_post_hoc"] = True
    test_result["model_bytes"] = model_path.stat().st_size
    study["test"] = test_result
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    study["process_peak_rss_mb"] = round(peak/(1024*1024 if sys.platform=="darwin" else 1024),2)
    report_path.write_text(json.dumps(study, indent=2))
    labels = pd.DataFrame({"case_id": ids.to_numpy(), "label": test[LABEL].to_numpy(), "prediction": pred})
    for c, score in zip(model.classes_, scores.T):
        labels[f"score_{c}"] = score
    labels.to_csv(args.out / "test_evaluator_only.csv", index=False)
    print(json.dumps({"selected": best, "test_accuracy": test_result["accuracy"],
                      "test_macro_f1": test_result["macro_f1"],
                      "test_benign_f1": test_result["per_class"]["benign"]["f1-score"],
                      "test_bruteforce_f1": test_result["per_class"]["bruteforce"]["f1-score"]}), flush=True)


if __name__ == "__main__":
    main()
