"""Recompute the structural checks from saved actual trace and assessment files."""
import argparse
from pathlib import Path

from .harness import validate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("artifacts/paired_evaluation/ollama"))
    args = parser.parse_args()
    for config in ["baseline", "compact"]:
        dirs = sorted(p for p in (args.root / config).glob("test-*") if (p / "assessment.json").exists())
        valid = sum(validate(p)["structurally_valid"] for p in dirs)
        print(f"{config}: {valid}/{len(dirs)} structural evidence checks passed")


if __name__ == "__main__":
    main()
