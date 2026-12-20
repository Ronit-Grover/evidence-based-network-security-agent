"""Stream a reproducible schema/missingness profile without training or labels in agent context."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from .detector import CAT, FEATURES, NUM, sha256


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("artifacts/detector/data_profile.json"))
    args = parser.parse_args()
    with args.csv.open(newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        missing = Counter()
        placeholders = Counter()
        classes = Counter()
        cardinality = {c: set() for c in CAT}
        n = 0
        for row in reader:
            n += 1
            classes[row["attack_category"]] += 1
            for c, value in row.items():
                if value is None or value.strip() == "":
                    missing[c] += 1
                elif value == "-":
                    placeholders[c] += 1
            for c in CAT:
                cardinality[c].add(row[c])
    profile = {"file": args.csv.name, "sha256": sha256(args.csv), "rows": n,
               "columns": columns, "model_numeric_features": NUM,
               "model_categorical_features": CAT,
               "missing_empty_counts": dict(missing), "placeholder_dash_counts": dict(placeholders),
               "categorical_unique_counts": {c: len(values) for c, values in cardinality.items()},
               "class_counts": dict(classes),
               "note": "Zeek '-' denotes unavailable service for many rows and is an explicit category unless remapped. Empty history is excluded from model inputs."}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(profile, indent=2))
    print(json.dumps({"rows": n, "missing": dict(missing), "placeholder": dict(placeholders),
                      "categorical_cardinality": profile["categorical_unique_counts"]}, indent=2))


if __name__ == "__main__":
    main()
