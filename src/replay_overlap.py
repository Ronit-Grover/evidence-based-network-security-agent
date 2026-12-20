"""Replay compact cases that coincided with a separate hosted smoke test."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil

from .harness import OllamaClient, investigate
from .tools import EvidenceTools


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", type=Path, default=Path("artifacts/paired_evaluation/ollama/overlap_replay.json"))
    args = parser.parse_args()
    data = json.loads(args.record.read_text())
    root = args.record.parent
    if not (root / "compact/summary.json").exists():
        raise SystemExit("Wait for the entire original 24-case compact batch to finish")
    tools = EvidenceTools(Path("artifacts/fixed_cases/blind_cases.csv"),
                          Path("artifacts/detector/model.joblib"), Path("knowledge/passages.json"))
    client = OllamaClient()
    archive = Path("artifacts/overlapped_compact_originals")
    archive.mkdir(parents=True, exist_ok=True)
    for case_id in data["compact_case_ids_to_replay"]:
        dest = root / "compact" / case_id
        old = archive / case_id
        if old.exists() and (dest / "assessment.json").exists():
            print(f"already replayed {case_id}", flush=True)
            continue
        if not old.exists():
            shutil.move(dest, old)
        result = investigate(case_id, tools, client, dest, compact=True)
        print(f"replayed {case_id}: {result['assessment']['decision']} "
              f"tools={result['validation']['all_required_completed']}", flush=True)
    data["replay_complete"] = True
    data["replayed_utc"] = datetime.now(timezone.utc).isoformat()
    args.record.write_text(json.dumps(data, indent=2))
    print(f"Replayed {len(data['compact_case_ids_to_replay'])} cases; originals in {archive}")


if __name__ == "__main__":
    main()
