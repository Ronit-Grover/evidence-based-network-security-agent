"""Verify and export only the approved RF. No hyperparameter search or agent code.

Run from the original project root using the pinned environment. For a release
replay, use replay_release.py instead. Historical files are read-only inputs.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import platform
import shutil
import sys
import time
import resource
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from src.detector import CLASSES, FEATURES, NUM, CAT, LABEL, make_pipeline, sha256
from scripts.optimize_rf import verify_cases, measure
from rf_review.prepare import reconstruct

ROOT = Path(__file__).resolve().parent
SOURCE = Path("artifacts/rf_optimization")
ORIGINAL = Path("artifacts/detector")
MODEL = SOURCE / "selected_model.joblib"
ID = "netslab-rf75-mf50-depth30-seed73-v1"
SEED = 81237


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False, default=lambda x: x.item()))


def assert_scores(scores, label):
    assert scores.ndim == 2 and scores.shape[1] == len(CLASSES), label
    assert np.isfinite(scores).all() and (scores >= 0).all() and (scores <= 1).all(), label
    np.testing.assert_allclose(scores.sum(1), 1, rtol=0, atol=1e-12)


def assert_metrics(actual, saved):
    assert actual["confusion_matrix"] == saved["confusion_matrix"]
    for k in ("accuracy", "macro_f1", "macro_precision", "macro_recall", "benign_false_positive_rate"):
        np.testing.assert_allclose(actual[k], saved[k], rtol=0, atol=1e-12)
    for c in CLASSES:
        for k in ("precision", "recall", "f1-score", "support"):
            # Earlier study stored these in classification_report format.
            np.testing.assert_allclose(actual["per_class"][c][k], saved["per_class"][c][k], rtol=0, atol=1e-12)


def make_benign_reference(benign):
    out = {"source": "All benign rows of frozen training partition before RF class sampling",
           "rows": len(benign), "numeric": {}, "categorical": {}}
    for c in NUM:
        q = benign[c].quantile([.05, .25, .5, .75, .95])
        out["numeric"][c] = {"count": int(benign[c].count()), "missing": int(benign[c].isna().sum()),
                             **{k: float(v) for k, v in zip(["p05", "p25", "median", "p75", "p95"], q)},
                             "min": float(benign[c].min()), "max": float(benign[c].max())}
    for c in CAT:
        out["categorical"][c] = {"mode": str(benign[c].mode()[0]),
                                 "counts": {str(k): int(v) for k, v in benign[c].value_counts().items()},
                                 "missing": int(benign[c].isna().sum())}
    return out


def refit(t, bundle, cfg):
    x = pd.concat([g.sample(n=min(len(g), cfg["cap"]), random_state=73) for _, g in t.groupby(LABEL)])
    counts = x[LABEL].value_counts()
    weights = {c: float(np.sqrt(len(x)/(len(CLASSES)*counts[c]))) for c in CLASSES}
    model = make_pipeline().set_params(model__max_depth=cfg["depth"], model__min_samples_leaf=cfg["leaf"],
                                       model__max_features=cfg["features"], model__class_weight=weights)
    assert model.get_params()["model"].get_params() == bundle["pipeline"][-1].get_params()
    start = time.perf_counter()
    model.fit(x[FEATURES], x[LABEL])
    elapsed = time.perf_counter() - start
    return model, elapsed, counts.to_dict(), hashlib.sha256(x.index.to_numpy(dtype="<i8").tobytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=ROOT/"release")
    args = ap.parse_args()
    out = args.out
    assert not out.exists(), "Choose a new output directory; never overwrite a release."
    out.mkdir()
    agent = out/"agent_inputs"
    evaluator = out/"evaluator_only"
    evidence = out/"evidence"
    for p in [agent, evaluator, evidence]:
        p.mkdir()
    bundle = joblib.load(MODEL)
    model = bundle["pipeline"]
    assert set(bundle) == {"pipeline", "reference", "features", "classes"}
    assert bundle["features"] == FEATURES and bundle["classes"] == CLASSES
    assert list(model.classes_) == CLASSES and list(model.feature_names_in_) == FEATURES
    pretrained = model.named_steps["preprocess"]
    assert list(pretrained.feature_names_in_) == FEATURES
    study = json.loads((SOURCE/"study.json").read_text())
    name = study["locked_candidate"]
    assert name == "rf75_more_features"
    cfg = next(c for c in study["configs"] if c["name"] == name)
    v_saved = next(c for c in study["candidates"] if c["name"] == name)
    assert max(study["candidates"], key=lambda o:(o["macro_f1"],o["accuracy"]))["name"] == name
    d, (ti, vi, qi), audit = reconstruct(args.csv)
    assert audit == json.loads(Path("rf_review/results/partition.json").read_text())
    assert d[FEATURES].duplicated().sum() == 0
    print("Frozen cohort matches prior hashes, class counts, and disjoint groups/UIDs.", flush=True)
    t = d.iloc[ti].copy()
    benign = t[t[LABEL]=="benign"][FEATURES]
    reference = make_benign_reference(benign)
    expected = {c: reference["numeric"][c]["median"] if c in NUM else reference["categorical"][c]["mode"] for c in FEATURES}
    assert expected == bundle["reference"]
    dump(agent/"benign_reference.json", reference)
    print("Training-only benign reference reproduced for all 19 features.", flush=True)
    fitted, fit_s, counts, sample_hash = refit(t, bundle, cfg)
    assert counts == v_saved["training_class_counts"]
    np.testing.assert_array_equal(fitted[0].get_feature_names_out(), pretrained.get_feature_names_out())
    np.testing.assert_array_equal(fitted[0].named_transformers_["num"].statistics_,
                                  pretrained.named_transformers_["num"].statistics_)
    np.testing.assert_array_equal(fitted[0].named_transformers_["cat"]["fill"].statistics_,
                                  pretrained.named_transformers_["cat"]["fill"].statistics_)
    for a, b in zip(fitted[0].named_transformers_["cat"]["onehot"].categories_,
                    pretrained.named_transformers_["cat"]["onehot"].categories_):
        np.testing.assert_array_equal(a, b)
    del t, benign
    shutil.copyfile(MODEL, agent/"detector.joblib")
    assert sha256(agent/"detector.joblib") == sha256(MODEL)
    all_ids = set()
    rng = np.random.default_rng(SEED)
    results = {}
    for key, idx, saved in [("validation", vi, v_saved), ("test", qi, study["test"])]:
        p = d.iloc[idx]
        prior_ids = verify_cases(p, key, ORIGINAL)
        # Evaluate the saved approved bundle, then independently refit the exact configuration.
        result, pred, scores = measure(model, p, name)
        assert_scores(scores, key)
        assert_metrics(result, saved)
        refit_scores = fitted.predict_proba(p[FEATURES])
        assert_scores(refit_scores, key+" refit")
        np.testing.assert_allclose(scores, refit_scores, atol=1e-12, rtol=0)
        np.testing.assert_array_equal(pred, fitted.classes_[refit_scores.argmax(1)])
        np.testing.assert_array_equal(pred, model.predict(p[FEATURES]))
        result["refit_max_score_delta"] = float(np.max(np.abs(scores-refit_scores)))
        result["historical_score_max_delta"] = None
        result["historical_labels_verified"] = key == "test"
        if key == "test":
            historical = pd.read_csv(SOURCE/"test_evaluator_only.csv")
            assert historical.case_id.equals(prior_ids)
            np.testing.assert_array_equal(historical.label, p[LABEL])
            np.testing.assert_array_equal(historical.prediction, pred)
            historic_scores = historical[["score_"+c for c in CLASSES]].to_numpy()
            np.testing.assert_allclose(historic_scores, scores, atol=1e-12, rtol=0)
            result["historical_score_max_delta"] = float(np.max(np.abs(historic_scores-scores)))
        # Opaque IDs and a shuffled order prevent old row order or class-block selection from being visible.
        ids = ["flow-"+rng.bytes(12).hex() for _ in range(len(p))]
        assert len(set(ids)) == len(p) and not (set(ids)&all_ids)
        all_ids.update(ids)
        blind = p[FEATURES].reset_index(drop=True).copy()
        blind.insert(0, "case_id", ids)
        truth = pd.DataFrame({"case_id": ids, "prior_case_id": prior_ids.to_numpy(),
                              "label": p[LABEL].to_numpy(), "prediction": pred})
        for i, c in enumerate(CLASSES): truth["score_"+c] = scores[:, i]
        order = rng.permutation(len(blind))
        blind.iloc[order].to_csv(agent/(key+"_flows.csv"), index=False)
        truth.iloc[order].to_csv(evaluator/(key+"_predictions.csv"), index=False)
        # Verify exact agent-only data round-trip, ID joins and scores.
        reloaded = pd.read_csv(agent/(key+"_flows.csv"), low_memory=False)
        labels = pd.read_csv(evaluator/(key+"_predictions.csv"))
        assert reloaded.columns.tolist() == ["case_id"]+FEATURES
        assert labels.case_id.equals(reloaded.case_id) and reloaded.case_id.is_unique
        reloaded_scores = model.predict_proba(reloaded[FEATURES])
        stored_scores = labels[["score_"+c for c in CLASSES]].to_numpy()
        np.testing.assert_allclose(reloaded_scores, stored_scores, atol=1e-12, rtol=0)
        np.testing.assert_array_equal(model.classes_[reloaded_scores.argmax(1)], labels.prediction)
        result["blind_csv_score_max_delta"] = float(np.max(np.abs(reloaded_scores-stored_scores)))
        result["evaluation_status"] = ("model_selection_validation" if key=="validation" else "previously_inspected_test_exploratory")
        results[key] = result
        print(key, "verified", len(p), "rows", result["accuracy"], result["macro_f1"],
              "refit max delta", result["refit_max_score_delta"], flush=True)
    # Schema for a future integration; no harness or tool changes.
    dump(agent/"detector_contract.json", {
        "model_id": ID, "model_sha256": sha256(MODEL), "class_order": CLASSES,
        "required_columns": ["case_id"]+FEATURES, "numeric_features": NUM, "categorical_features": CAT,
        "encoded_features": pretrained.get_feature_names_out().tolist(),
        "preprocessing": {"numeric": "median imputation", "categorical": "most-frequent imputation then one-hot; ignore unknown categories",
                           "fit_scope": "sampled training only", "placeholder_dash": "retained as explicit unknown service"},
        "decision_rule": "argmax of the six unmodified RF predict_proba scores in class_order",
        "score_semantics": "Mean tree class-probability estimates; uncalibrated for incident certainty",
        "reference_scope": "62237 benign training rows; original median/mode retained in model; richer numeric quantiles and category counts in benign_reference.json",
        "case_scope": "one retained connection per case; no neighbour, packet sequence, actual authentication result or capture timestamp",
        "case_id": "opaque random 96-bit ID, seeded for reproducibility; offline mapping in evaluator_only; row order shuffled",
        "runtime_boundary": "Only agent_inputs may be exposed to future investigation tools. No evaluator directory, raw labelled CSV, UID or attack subtype.",
        "unknown_categorical": "accepted using frozen encoder; unknown category all-zero for that column; disclose missing or unfamiliar values",
    })
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    dump(evidence/"verification.json", {
        "status": "passed", "approved_reference": name, "model_id": ID, "model_sha256": sha256(MODEL),
        "partition": audit, "fit_s": fit_s, "sample_counts": counts, "sample_order_sha256": sample_hash,
        "encoded_feature_count": len(pretrained.get_feature_names_out()), "estimator_parameters": model[-1].get_params(),
        "process_peak_rss_mib": peak/(1024**2 if sys.platform=="darwin" else 1024),
        "environment": {"python": sys.version, "platform": platform.platform(), "machine": platform.machine(),
                        "numpy": np.__version__, "pandas": pd.__version__, "scikit-learn": sklearn.__version__, "joblib": joblib.__version__},
        "opaque_id_seed": SEED, "results": results,
        "verification_scope": "No new fitting configuration or model selection; deterministic refit for verification only. Historical validation scores not saved individually; confusion matrix and metrics reproduced. All prior test scores and labels checked against regenerated outputs."
    })
    dump(evidence/"metrics.json", results)
    print("PASS: approved model copied byte-for-byte; full partitions and blind CSV scores verified.", flush=True)


if __name__ == "__main__":
    main()
