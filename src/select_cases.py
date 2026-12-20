"""Freeze a blinded, class-balanced diagnostic set from untouched test rows."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .detector import CLASSES


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--detector", type=Path, default=Path("artifacts/detector"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/fixed_cases"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    labels = pd.read_csv(args.detector / "test_evaluator_only.csv")
    cases = pd.read_csv(args.detector / "test_cases.csv")
    rng = np.random.default_rng(2718)
    selected = []
    for label in CLASSES:
        part = labels[labels.label == label]
        correct = part[part.label == part.prediction]
        errors = part[part.label != part.prediction]
        # One ordinary correct case, one low-confidence correct case, two errors.
        chosen = [int(rng.choice(correct.index.to_numpy())),
                  int(correct.sort_values(f"score_{label}").index[0])]
        chosen.extend(int(v) for v in rng.choice(errors.index.to_numpy(), size=2, replace=False))
        selected.extend(chosen)
    # The agent receives only the blind CSV; evaluator truth remains separate.
    cases.iloc[selected].to_csv(args.out / "blind_cases.csv", index=False)
    labels.iloc[selected].to_csv(args.out / "evaluator_only.csv", index=False)
    selection = {
        "random_seed": 2718,
        "strategy": "Per true class: one seeded ordinary correct, lowest-score correct, two seeded detector errors. Selection uses detector predictions and true labels for difficulty; agent sees neither.",
        "count": len(selected),
        "case_ids": labels.iloc[selected].case_id.tolist(),
    }
    (args.out / "selection.json").write_text(json.dumps(selection, indent=2))
    print(json.dumps({"count": len(selected), "blind_path": str(args.out / "blind_cases.csv")}))


if __name__ == "__main__":
    main()
