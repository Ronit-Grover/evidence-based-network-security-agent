"""Create an explicit, secret-free submission archive from measured project files."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
SINGLE_FILES = [
    "README.md", "PLAN.md", "requirements.txt", ".env.example", ".gitignore",
    "Modelfile.local", "outputs/Evidence_Based_Network_Security_Agent_Report.pdf",
    "artifacts/local_model_footprint.json", "artifacts/human_audit.csv",
]
DIRS = [
    "src", "scripts", "knowledge", "docs", "report", "artifacts/figures",
    "artifacts/fixed_cases", "artifacts/paired_evaluation/ollama",
    "artifacts/overlapped_compact_originals",
    "artifacts/glm_attempt_budget240", "artifacts/glm_attempt_timeout150",
]
DETECTOR_FILES = [
    "model.joblib", "metadata.json", "metrics.json", "training_resources.json",
    "data_profile.json", "kaggle_metadata_summary.json", "test_evaluator_only.csv",
]
BLOCKED_PARTS = {".env", ".venv", "__pycache__", ".DS_Store"}


def release_files(include_nim: bool) -> list[Path]:
    paths = [ROOT / path for path in SINGLE_FILES]
    paths.extend(ROOT / "artifacts/detector" / name for name in DETECTOR_FILES)
    dirs = DIRS + (["artifacts/paired_evaluation/nim", "artifacts/glm_sample"] if include_nim else [])
    for directory in dirs:
        root = ROOT / directory
        if root.exists():
            paths.extend(path for path in root.rglob("*") if path.is_file())
    return sorted({p for p in paths if p.exists() and not BLOCKED_PARTS.intersection(p.relative_to(ROOT).parts)
                   and p.suffix != ".pyc" and p.name not in {"Network_Dataset.csv", "report_draft.md"}})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/NetsLab_Agent_Submission.zip")
    parser.add_argument("--include-nim", action="store_true")
    parser.add_argument("--draft", action="store_true", help="Allow incomplete results during inspection")
    args = parser.parse_args()
    required = [ROOT / "outputs/Evidence_Based_Network_Security_Agent_Report.pdf",
                ROOT / "artifacts/paired_evaluation/ollama/baseline/summary.json",
                ROOT / "artifacts/paired_evaluation/ollama/compact/summary.json",
                ROOT / "artifacts/human_audit_summary.json",
                ROOT / "artifacts/failure_diagnostic_summary.json"]
    if not args.draft and any(not p.exists() for p in required):
        raise SystemExit("Final report, both local summaries, audit and diagnostic are required")
    if not args.draft:
        report = PdfReader(str(required[0]))
        report_text = "\n".join(page.extract_text() or "" for page in report.pages)
        if len(report.pages) > 7 or any(mark in report_text for mark in ["DRAFT:", "[Insert", "await completed"]):
            raise SystemExit("Report exceeds six main pages plus references or contains draft text")
        for name in ["baseline", "compact"]:
            summary = json.loads((ROOT / f"artifacts/paired_evaluation/ollama/{name}/summary.json").read_text())
            if summary.get("count") != 24:
                raise SystemExit(f"Incomplete {name} evaluation: expected 24 cases")
        if args.include_nim:
            nim_sample = ROOT / "artifacts/glm_sample/validation.json"
            if not nim_sample.exists() or not json.loads(nim_sample.read_text()).get("all_required_completed"):
                raise SystemExit("NIM sample did not complete all four tools; omit --include-nim")
    files = release_files(args.include_nim)
    env_path = ROOT / ".env"
    if env_path.exists():
        secrets = [line.partition("=")[2].strip().strip('"').strip("'") for line in env_path.read_text().splitlines()
                   if line.startswith(("NVIDIA_API_KEY=", "GROQ_API_KEY="))]
        for path in files:
            content = path.read_bytes()
            if any(secret and secret.encode() in content for secret in secrets):
                raise SystemExit(f"Credential material found in {path.relative_to(ROOT)}; release blocked")
    manifest = {str(p.relative_to(ROOT)): {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                                           "bytes": p.stat().st_size} for p in files}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            archive.write(path, str(path.relative_to(ROOT)))
        archive.writestr("release_manifest.json", json.dumps({
            "files": manifest, "raw_dataset": "Download Network_Dataset.csv using the README; not bundled.",
            "note": "The evaluator-only labels are separate from the agent-visible blind cases."
        }, indent=2))
    print(f"{args.out}: {len(files)} files, {args.out.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
