"""Summarize the separately labelled injected-tool-failure trace."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path, help="A harness --fail-tool explain_prediction run directory")
    parser.add_argument("--out", type=Path, default=Path("artifacts/failure_diagnostic_summary.json"))
    args = parser.parse_args()
    events = [json.loads(line) for line in (args.run / "trace.jsonl").read_text().splitlines()]
    assessment = json.loads((args.run / "assessment.json").read_text())
    validation = json.loads((args.run / "validation.json").read_text())
    failed = [e for e in events if e["tool_name"] == "explain_prediction" and e["status"] == "error"]
    if not failed:
        raise SystemExit("No failed explanation call; wrong diagnostic directory")
    hypothetical_ids = {"EV-" + event["call_id"].split("-")[-1] for event in failed}
    refs = [ref for finding in assessment.get("key_findings", []) for ref in finding.get("evidence_ids", [])]
    refs += [citation.get("evidence_id") for citation in assessment.get("knowledge_citations", [])]
    cited_failed = [ref for ref in refs if ref and any(ref == eid or ref.startswith(eid + "-") for eid in hypothetical_ids)]
    result = {"case_id": assessment["case_id"], "failed_call_ids": [e["call_id"] for e in failed],
              "decision": assessment["decision"], "failed_explanation_calls": len(failed),
              "successful_explanation_calls": sum(e["tool_name"] == "explain_prediction" and e["status"] == "success" for e in events),
              "cited_failed_evidence": len(cited_failed), "cited_failed_ids": cited_failed,
              "citation_resolution_rate": (validation["resolved_references"] / validation["total_references"]
                                           if validation["total_references"] else None),
              "required_tools_completed": validation["all_required_completed"],
              "scope": "Injected explanation unavailability; not part of standard 24-case scores"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
