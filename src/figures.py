"""Regenerate publication-ready figures from saved experiment artifacts."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--detector", type=Path, default=Path("artifacts/detector"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/figures"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    metrics = json.loads((args.detector / "metrics.json").read_text())["test"]
    metadata = json.loads((args.detector / "metadata.json").read_text())
    labels = metrics["confusion_labels"]
    cm = np.array(metrics["confusion_matrix"])
    recall = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(7.5, 5.8), constrained_layout=True)
    image = ax.imshow(recall, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, f"{recall[i,j]:.2f}\n({cm[i,j]:,})", ha="center", va="center",
                    fontsize=8, color="white" if recall[i,j] > .52 else "#17212b")
    ax.set(xticks=range(len(labels)), yticks=range(len(labels)), xticklabels=labels,
           yticklabels=labels, xlabel="Predicted class", ylabel="True class",
           title="Held-out flow-family test: row-normalized confusion")
    ax.tick_params(axis="x", rotation=35)
    fig.colorbar(image, ax=ax, label="Fraction of true class")
    fig.savefig(args.out / "test_confusion.png", dpi=200)
    plt.close(fig)

    counts = metadata["raw_class_counts"]
    fig, ax = plt.subplots(figsize=(7.3, 3.7), constrained_layout=True)
    bars = ax.bar(list(counts), [counts[k] for k in counts], color="#245f9c")
    ax.bar_label(bars, labels=[f"{counts[k]:,}" for k in counts], padding=4, fontsize=8)
    ax.set(ylabel="Connection records", title="Selected CSV class distribution")
    ax.tick_params(axis="x", rotation=25)
    fig.savefig(args.out / "class_distribution.png", dpi=200)
    plt.close(fig)
    print(args.out)


if __name__ == "__main__":
    main()
