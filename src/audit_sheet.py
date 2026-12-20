"""Make a human claim-audit worksheet from actual trace/results; no model judge."""
import argparse
import json
from pathlib import Path

import pandas as pd


def build(root: Path, selection: Path, out: Path):
    ids = json.loads(selection.read_text())["case_ids"]
    sample = [ids[j] for j in range(0, len(ids), 4)] + [ids[j] for j in range(2, len(ids), 4)]
    rows = []
    missing = []
    for config in ["baseline", "compact"]:
        for case_id in sample:
            folder = root / config / case_id
            if not (folder / "assessment.json").exists():
                missing.append(f"{config}/{case_id}")
                continue
            assessment = json.loads((folder / "assessment.json").read_text())
            events = [json.loads(line) for line in (folder / "trace.jsonl").read_text().splitlines()]
            evidence = {}
            for event in events:
                if event["status"] == "success":
                    evidence[event["evidence_id"]] = event["result"]
                    for passage in event["result"].get("passages", []):
                        evidence[passage["evidence_id"]] = passage
            for i, finding in enumerate(assessment.get("key_findings", []), 1):
                cited = finding.get("evidence_ids", [])
                rows.append({"configuration": config, "case_id": case_id, "finding": i,
                             "claim": finding.get("claim", ""), "evidence_ids": ",".join(cited),
                             "actual_evidence": json.dumps({key: evidence.get(key) for key in cited}, default=str),
                             "trace_path": str(folder / "trace.jsonl"),
                             "assessment_path": str(folder / "assessment.json"),
                             "supported_y_n": "", "reason_if_unsupported": "",
                             "alternatives_adequate_y_n": "", "recommendation_proportionate_y_n": ""})
    if missing:
        raise FileNotFoundError(f"Audit sample has missing case reports: {missing}")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"{len(rows)} factual findings across {len(sample)} selected cases x two configurations -> {out}")


def summarize(sheet: Path, summary_out: Path):
    df = pd.read_csv(sheet, keep_default_na=False)
    decisions = set(df.supported_y_n.str.lower().str.strip())
    if not decisions <= {"y", "n"}:
        raise ValueError(f"All claims must be marked y/n by the human auditor; remaining: {sorted(decisions - {'y', 'n'})}")
    unsupported = int((df.supported_y_n.str.lower() == "n").sum())
    by_config = {}
    for config, part in df.groupby("configuration"):
        by_config[str(config)] = {"audited_claims": len(part),
                                  "unsupported_claims": int((part.supported_y_n.str.lower() == "n").sum())}
    result = {"audited_claims": len(df), "unsupported_claims": unsupported,
              "unsupported_claim_rate": unsupported / len(df) if len(df) else None,
              "audited_cases": int(df[["configuration", "case_id"]].drop_duplicates().shape[0]),
              "zero_claim_reports": 24 - int(df[["configuration", "case_id"]].drop_duplicates().shape[0]),
              "by_configuration": by_config,
              "reviewer": "Ronit Grover (author; manual trace review)",
              "scope": "Preselected factual findings; alternatives and recommendations require separate qualitative notes."}
    summary_out.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("artifacts/paired_evaluation/ollama"))
    parser.add_argument("--selection", type=Path, default=Path("artifacts/fixed_cases/selection.json"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/human_audit.csv"))
    parser.add_argument("--summarize", action="store_true")
    parser.add_argument("--summary-out", type=Path, default=Path("artifacts/human_audit_summary.json"))
    args = parser.parse_args()
    summarize(args.out, args.summary_out) if args.summarize else build(args.root, args.selection, args.out)


if __name__ == "__main__":
    main()
