"""Paired fixed-case evaluation; truth is loaded only after investigations finish."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

from .detector import CLASSES
from .harness import NIMClient, OllamaClient, GroqClient, investigate, load_dotenv
from .tools import EvidenceTools


def summarize(config_dir: Path, labels: pd.DataFrame) -> dict:
    rows = []
    for _, label in labels.iterrows():
        case_dir = config_dir / label.case_id
        if not (case_dir / "assessment.json").exists():
            continue
        assessment = json.loads((case_dir / "assessment.json").read_text())
        validation = json.loads((case_dir / "validation.json").read_text())
        resources = json.loads((case_dir / "resources.json").read_text())
        decision = assessment.get("decision")
        predicted = assessment.get("suspected_class") if decision == "attack" else (
            "benign" if decision == "benign" else "abstain")
        if predicted not in CLASSES:
            predicted = "abstain"
        rows.append({"case_id": label.case_id, "true_label": label.label,
                     "decision": decision, "agent_class": predicted,
                     "detector_class": label.prediction,
                     "all_tools": validation["all_required_completed"],
                     "structurally_valid": validation["structurally_valid"],
                     "resolved_refs": validation["resolved_references"],
                     "total_refs": validation["total_references"],
                     "finding_count": len(assessment.get("key_findings", [])), **resources})
    if not rows:
        return {"count": 0}
    frame = pd.DataFrame(rows)
    frame.to_csv(config_dir / "case_results.csv", index=False)
    covered = frame.agent_class != "abstain"
    benign = frame.true_label == "benign"
    attack = frame.agent_class.isin([c for c in CLASSES if c != "benign"])
    result = {"count": len(frame), "total_fixed_cases": len(labels),
              "decision_accuracy_abstentions_wrong": accuracy_score(frame.true_label, frame.agent_class),
              "macro_f1_abstentions_count_as_false_negatives": f1_score(frame.true_label, frame.agent_class, labels=CLASSES, average="macro", zero_division=0),
              "false_positive_rate_benign_to_attack": float(attack[benign].mean()),
              "abstention_rate": float((~covered).mean()), "coverage": float(covered.mean()),
              "selective_accuracy": float((frame.loc[covered, "true_label"] == frame.loc[covered, "agent_class"]).mean()) if covered.any() else None,
              "required_tool_completion_rate": float(frame.all_tools.mean()),
              "structurally_valid_rate": float(frame.structurally_valid.mean()),
              "citation_resolution_rate": float(frame.resolved_refs.sum() / frame.total_refs.sum()) if frame.total_refs.sum() else None,
              "resources_mean": {k: round(float(frame[k].mean()), 3) for k in
                                 ["wall_time_s", "input_tokens", "output_tokens", "tool_calls", "llm_calls", "local_process_peak_rss_mb", "local_process_cpu_s"]},
              "resources_range": {k: [round(float(frame[k].min()), 3), round(float(frame[k].max()), 3)] for k in
                                  ["wall_time_s", "input_tokens", "output_tokens", "tool_calls", "llm_calls", "local_process_peak_rss_mb", "local_process_cpu_s"]}}
    (config_dir / "summary.json").write_text(json.dumps(result, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("artifacts/paired_evaluation"))
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--pause", type=float, default=2.0)
    parser.add_argument("--config", choices=["baseline", "compact", "both"], default="both")
    parser.add_argument("--provider", choices=["nim", "ollama", "groq"], default="nim")
    args = parser.parse_args()
    load_dotenv(Path(".env"))
    client = {"nim": NIMClient, "ollama": OllamaClient, "groq": GroqClient}[args.provider]()
    cases_path = Path("artifacts/fixed_cases/blind_cases.csv")
    tools = EvidenceTools(cases_path, Path("artifacts/detector/model.joblib"), Path("knowledge/passages.json"))
    selected = pd.read_csv(cases_path).case_id.tolist()[:args.limit]
    for config in (["baseline", "compact"] if args.config == "both" else [args.config]):
        folder = args.out / args.provider / config
        folder.mkdir(parents=True, exist_ok=True)
        for i, case_id in enumerate(selected, 1):
            dest = folder / case_id
            if (dest / "assessment.json").exists():
                print(f"{config} {i}/{len(selected)} {case_id}: already present", flush=True)
                continue
            result = investigate(case_id, tools, client, dest, compact=config == "compact")
            print(f"{config} {i}/{len(selected)} {case_id}: {result['assessment']['decision']} "
                  f"tools={result['validation']['all_required_completed']} "
                  f"{result['resources']['wall_time_s']}s", flush=True)
            time.sleep(args.pause)
        # Truth enters this evaluator only after all chosen investigations finished.
        labels = pd.read_csv("artifacts/fixed_cases/evaluator_only.csv")
        print(json.dumps({config: summarize(folder, labels.iloc[:args.limit])}, indent=2))


if __name__ == "__main__":
    main()
