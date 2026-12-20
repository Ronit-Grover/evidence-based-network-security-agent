"""Reproduce the approved RF from the source CSV and verify the released tables.

Run at the root of the extracted archive. This writes no model or results.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from part1_final.verify_release import (
    ID, ROOT, FEATURES, CLASSES, LABEL, assert_scores, assert_metrics,
    make_benign_reference, refit, SEED,
)
from rf_review.prepare import reconstruct
from scripts.optimize_rf import measure
from src.detector import sha256


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, type=Path)
    ap.add_argument("--release", default=ROOT/"release", type=Path)
    args = ap.parse_args()
    a = args.release/"agent_inputs"
    e = args.release/"evaluator_only"
    v = json.loads((args.release/"evidence/verification.json").read_text())
    contract = json.loads((a/"detector_contract.json").read_text())
    assert contract["model_id"] == v["model_id"] == ID
    assert sha256(a/"detector.joblib") == v["model_sha256"] == contract["model_sha256"]
    bundle = joblib.load(a/"detector.joblib")
    assert bundle["features"] == FEATURES and bundle["classes"] == list(bundle["pipeline"].classes_) == CLASSES
    d, (ti, vi, qi), audit = reconstruct(args.csv)
    assert audit == v["partition"]
    t = d.iloc[ti]
    cfg = {"cap": 75000, "depth": 30, "leaf": 2, "features": 0.5}
    model, elapsed, counts, h = refit(t, bundle, cfg)
    assert counts == v["sample_counts"] and h == v["sample_order_sha256"]
    assert make_benign_reference(t[t[LABEL]=="benign"][FEATURES]) == json.loads((a/"benign_reference.json").read_text())
    rng = np.random.default_rng(SEED)
    for name, idx in [("validation", vi), ("test", qi)]:
        part = d.iloc[idx]
        r, y, scores = measure(model, part, v["approved_reference"])
        assert_scores(scores, name)
        assert_metrics(r, v["results"][name])
        ids = np.array(["flow-"+rng.bytes(12).hex() for _ in range(len(part))])
        order = rng.permutation(len(part))
        blind = pd.read_csv(a/(name+"_flows.csv"))
        truth = pd.read_csv(e/(name+"_predictions.csv"))
        assert list(blind.columns) == ["case_id"]+FEATURES
        np.testing.assert_array_equal(blind.case_id, ids[order])
        np.testing.assert_array_equal(blind.case_id, truth.case_id)
        np.testing.assert_array_equal(truth.label, part[LABEL].to_numpy()[order])
        np.testing.assert_array_equal(truth.prior_case_id, np.array([f"{name}-{i:07d}" for i in range(len(part))])[order])
        np.testing.assert_array_equal(truth.prediction, y[order])
        pd.testing.assert_frame_equal(blind[FEATURES], part[FEATURES].iloc[order].reset_index(drop=True),
                                      check_dtype=False, check_exact=False, atol=1e-12, rtol=1e-12)
        s = truth[["score_"+c for c in CLASSES]].to_numpy()
        np.testing.assert_allclose(scores[order], s, atol=1e-12, rtol=0)
        np.testing.assert_allclose(bundle["pipeline"].predict_proba(blind[FEATURES]), s, atol=1e-12, rtol=0)
        print(name, "PASS", len(part), "full-partition predictions and class scores", flush=True)
    print("Reproduction PASS. Refit seconds:", elapsed, flush=True)


if __name__ == "__main__":
    main()
