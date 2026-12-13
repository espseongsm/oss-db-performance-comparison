"""Compare saved PostgreSQL and pgrust results: checksum table, speedups, chart."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ENGINES = ("postgres", "pgrust", "pgrust-columnar")
LABELS = {
    "postgres": "PostgreSQL 17.5",
    "pgrust": "pgrust (row)",
    "pgrust-columnar": "pgrust (columnar)",
}
# Categorical slots 1-3 of the dataviz reference palette (validated all-pairs).
COLORS = {"postgres": "#257de0", "pgrust": "#f47230", "pgrust-columnar": "#00b894"}
QUERIES = ("small", "medium", "large", "join")
QUERY_LABELS = {
    "small": "Point lookup (id =)",
    "medium": "Filter + group (100 days)",
    "large": "Full-scan group",
    "join": "Join + group",
}


def load(run_dir: Path) -> tuple[dict, dict, int]:
    summaries, validations = {}, {}
    for engine in ENGINES:
        summaries[engine] = json.loads((run_dir / engine / "summary.json").read_text())
        validations[engine] = json.loads(
            (run_dir / engine / "validation.json").read_text()
        )
    return summaries, validations, summaries["postgres"]["rows"]


def checksums_match(validations: dict) -> dict[str, bool]:
    return {
        query: len({validations[e]["queries"][query]["digest"] for e in ENGINES}) == 1
        for query in QUERIES
    }


def chart(summaries: dict, rows: int, runs: int, output: Path) -> None:
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.6))
    for ax, query in zip(axes, QUERIES):
        for x, engine in enumerate(ENGINES):
            q = summaries[engine]["queries"][query]
            ax.bar(x, q["average_ms"], width=0.6, color=COLORS[engine], zorder=2)
            ax.errorbar(
                x,
                q["average_ms"],
                yerr=q["stddev_ms"],
                color="#191919",
                capsize=4,
                linewidth=1,
                zorder=3,
            )
            ax.annotate(
                f"{q['average_ms']:,.{1 if q['average_ms'] < 10 else 0}f}",
                (x, q["average_ms"] + q["stddev_ms"]),
                textcoords="offset points",
                xytext=(0, 3),
                ha="center",
                fontsize=8,
                color="#191919",
            )
        ax.set_title(QUERY_LABELS[query], fontsize=10)
        ax.set_xticks(
            range(len(ENGINES)), [LABELS[e] for e in ENGINES], fontsize=7, rotation=15
        )
        ax.grid(axis="y", color="#e5e5e5", zorder=0)
        ax.spines[["top", "right"]].set_visible(False)
        ax.margins(y=0.15)
    axes[0].set_ylabel("ms (mean ± SD), lower is faster")
    fig.suptitle(
        f"Query time by engine, {rows:,} rows, {runs} warm runs each "
        "(each panel has its own y-axis)",
        fontsize=11,
    )
    fig.tight_layout()
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)


def report(run_dir: Path) -> str:
    summaries, validations, rows = load(run_dir)
    runs = summaries["postgres"]["queries"]["small"]["runs"]
    match = checksums_match(validations)
    chart(summaries, rows, runs, run_dir / "mean-sd.png")
    lines = [
        f"# PostgreSQL vs pgrust — {rows:,} rows, {runs} runs per query",
        "",
        "![mean-sd](mean-sd.png)",
        "",
        "| Query | "
        + " | ".join(f"{LABELS[e]} ms" for e in ENGINES)
        + " | row ÷ PG | columnar ÷ PG | Same checksum |",
        "|---|" + "---:|" * (len(ENGINES) + 2) + "---|",
    ]
    for query in QUERIES:
        q = {e: summaries[e]["queries"][query] for e in ENGINES}
        base = q["postgres"]["average_ms"]
        cells = [
            f"{q[e]['average_ms']:,.1f} ± {q[e]['stddev_ms']:,.1f}" for e in ENGINES
        ]
        speedups = [f"{base / q[e]['average_ms']:,.1f}x" for e in ENGINES[1:]]
        lines.append(
            f"| {QUERY_LABELS[query]} | "
            + " | ".join(cells + speedups)
            + f" | {'yes' if match[query] else '**NO**'} |"
        )
    lines += [
        "",
        "`÷ PG` = PostgreSQL mean ÷ pgrust mean (above 1x means pgrust is faster).",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    text = report(args.run_dir)
    (args.run_dir / "comparison.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
