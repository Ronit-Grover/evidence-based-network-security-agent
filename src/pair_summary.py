"""Paired case-level resource differences with a descriptive bootstrap interval."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


MEASURES = ["wall_time_s", "input_tokens", "output_tokens", "tool_calls", "llm_calls",
            "local_process_peak_rss_mb", "local_process_cpu_s"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("artifacts/paired_evaluation/ollama"))
    parser.add_argument("--expected", type=int, default=24)
    args = parser.parse_args()
    base = pd.read_csv(args.root / "baseline/case_results.csv")
    compact = pd.read_csv(args.root / "compact/case_results.csv")
    if len(base) != args.expected or len(compact) != args.expected:
        raise SystemExit("Pair is incomplete; rerun after all frozen cases finish")
    merged = base.merge(compact, on="case_id", suffixes=("_full", "_compact"), validate="one_to_one")
    if len(merged) != args.expected or not (merged.true_label_full == merged.true_label_compact).all():
        raise SystemExit("Case IDs or truth do not match between configurations")
    rng = np.random.default_rng(20261217)
    summary = {"n_pairs": len(merged), "difference_sign": "compact minus full",
               "interval": "descriptive 95% paired-case bootstrap percentile interval; 5000 seeded resamples",
               "sequential_order_caveat": "Full configuration ran first; time/order drift is possible."}
    for measure in MEASURES:
        delta = (merged[f"{measure}_compact"] - merged[f"{measure}_full"]).to_numpy(float)
        indices = rng.integers(0, len(delta), size=(5000, len(delta)))
        bootstrap = delta[indices].mean(axis=1)
        summary[measure] = {"mean_difference": round(float(delta.mean()), 3),
                            "median_difference": round(float(np.median(delta)), 3),
                            "min_difference": round(float(delta.min()), 3),
                            "max_difference": round(float(delta.max()), 3),
                            "bootstrap_95pct_mean_interval": [round(float(v), 3) for v in
                                                              np.quantile(bootstrap, [.025, .975])]}
        merged[f"delta_{measure}"] = delta
    summary["changed_decisions"] = int((merged.agent_class_full != merged.agent_class_compact).sum())
    (args.root / "paired_differences.csv").write_text(merged.to_csv(index=False))
    (args.root / "paired_summary.json").write_text(json.dumps(summary, indent=2))
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    x = merged.input_tokens_full.to_numpy(float)
    y = merged.input_tokens_compact.to_numpy(float)
    ax.scatter(x, y, s=36, alpha=.8, color="#245f9c", edgecolors="white", linewidths=.5)
    lower, upper = min(x.min(), y.min()) * .92, max(x.max(), y.max()) * 1.04
    ax.plot([lower, upper], [lower, upper], linestyle="--", color="#737d86", linewidth=1)
    ax.set(xlim=(lower, upper), ylim=(lower, upper), xlabel="Full response input tokens / case",
           ylabel="Compact response input tokens / case",
           title="Paired prompt-token use on 24 held-out investigations")
    ax.grid(alpha=.2)
    fig.tight_layout()
    figure_path = args.root.parents[1] / "figures/paired_tokens.png"
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(figure_path, dpi=180)
    plt.close(fig)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
