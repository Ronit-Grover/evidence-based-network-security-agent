"""Standalone Part 1 inference on blind cases (no LLM, harness, or evaluator)."""
import argparse
from pathlib import Path
import json
import hashlib
import joblib
import numpy as np
import pandas as pd


def predict(bundle_dir, blind):
    directory = Path(bundle_dir)
    contract = json.loads((directory/"detector_contract.json").read_text())
    path = directory/"detector.joblib"
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != contract["model_sha256"]:
            raise ValueError("Wrong detector artifact")
    if blind.columns.tolist() != contract["required_columns"]:
        raise ValueError("Expected exactly the blind schema in the recorded order")
    if not len(blind) or blind.case_id.isna().any() or not blind.case_id.is_unique:
        raise ValueError("Expected a nonempty file with unique case IDs")
    model = joblib.load(path)
    pipeline = model["pipeline"]
    if list(pipeline.classes_) != contract["class_order"] or model["features"] != contract["required_columns"][1:]:
        raise ValueError("Class or feature mapping mismatch")
    scores = pipeline.predict_proba(blind[model["features"]])
    if not np.isfinite(scores).all() or not np.allclose(scores.sum(axis=1), 1):
        raise ValueError("Invalid class scores")
    out = pd.DataFrame({"case_id": blind.case_id, "model_id": contract["model_id"],
                        "prediction": pipeline.classes_[scores.argmax(1)]})
    for i, c in enumerate(pipeline.classes_):
        out["score_"+str(c)] = scores[:,i]
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    predict(args.bundle, pd.read_csv(args.input)).to_csv(args.output, mode="x", index=False)
