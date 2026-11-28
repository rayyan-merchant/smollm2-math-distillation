"""Standalone scientific plots from the same validated report as the tables."""

import csv
import hashlib
import json
from pathlib import Path

from tinymath.analysis.tables import BENCHMARKS, NA, display


def write_figures(report: dict, output: Path | str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    prefix = "SYNTHETIC FIXTURE — " if report["fixture"] else ""
    main = report["tables"]["table1_main"]
    data = {}

    def save(fig, name, rows):
        fig.tight_layout()
        fig.savefig(output / (name + ".svg"))
        fig.savefig(output / (name + ".png"), dpi=150)
        plt.close(fig)
        data[name] = rows
        columns = list(dict.fromkeys(k for row in rows for k in row)) or ["status"]
        with (output / (name + ".csv")).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, ["evidence_kind", *columns])
            writer.writeheader()
            writer.writerows(
                {
                    "evidence_kind": "synthetic_fixture"
                    if report["fixture"]
                    else "research_results",
                    **{k: display(row.get(k)) for k in columns},
                }
                for row in (rows or [{"status": NA}])
            )

    def unavailable(ax):
        ax.text(0.5, 0.5, "not available", ha="center", va="center", transform=ax.transAxes)

    configs = list(dict.fromkeys(r["config"] for r in main))
    fig, axes = plt.subplots(1, 3, figsize=(14, max(3, len(configs) * 0.35)), squeeze=False)
    for ax, benchmark in zip(axes[0], BENCHMARKS):
        for position, cfg in enumerate(configs):
            row = next(r for r in main if r["config"] == cfg and r["benchmark"] == benchmark)
            if row["status"] != "available":
                ax.text(1, position, "not available", va="center", color="gray")
                continue
            ax.plot(row["accuracy_pp"], position, "o", color="tab:blue")
            if row.get("ci_low_pp") is not None:
                ax.hlines(position, row["ci_low_pp"], row["ci_high_pp"], color="tab:blue")
        ax.set(
            yticks=range(len(configs)),
            yticklabels=configs,
            xlim=(0, 100),
            xlabel="Accuracy (%)",
            title=benchmark,
        )
        ax.set_ylim(len(configs) - 0.5, -0.5)
    fig.suptitle(prefix + "Accuracy and 95% intervals")
    save(fig, "accuracy_intervals", main)

    fig, ax = plt.subplots(figsize=(6, 5))
    if report["val_test"]:
        for row in report["val_test"]:
            ax.scatter(row["validation_pp"], row["test_pp"])
            ax.annotate(row["config"], (row["validation_pp"], row["test_pp"]))
        ax.plot([0, 100], [0, 100], ":", color="gray")
    else:
        unavailable(ax)
    ax.set(
        xlim=(0, 100),
        ylim=(0, 100),
        xlabel="Validation accuracy (%)",
        ylabel="Test accuracy (%)",
        title=prefix + "Validation vs test",
    )
    save(fig, "validation_vs_test", report["val_test"])

    fig, ax = plt.subplots(figsize=(9, 5))
    categories = report["error_categories"]
    if categories:
        ax.barh([r["category"] for r in categories], [r["count"] for r in categories])
    else:
        unavailable(ax)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set(xlabel="Reviewed error count", title=prefix + "Human-reviewed error categories")
    save(fig, "error_categories", categories)

    fig, ax = plt.subplots(figsize=(8, 5))
    points = [r for r in main if r.get("mean_output_tokens") is not None]
    if points:
        for index, benchmark in enumerate(BENCHMARKS):
            rows = [r for r in points if r["benchmark"] == benchmark]
            if rows:
                ax.scatter(
                    [r["mean_output_tokens"] for r in rows],
                    [r["accuracy_pp"] for r in rows],
                    label=benchmark,
                    marker=("o", "s", "^")[index],
                    facecolors="none",
                    edgecolors=("tab:blue", "tab:orange", "tab:green")[index],
                    s=60 + 25 * index,
                )
        ax.legend()
        labeled = set()
        for row in points:
            key = (row["config"], row["mean_output_tokens"], row["accuracy_pp"])
            if key not in labeled:
                ax.annotate(row["config"], key[1:], xytext=(5, 5), textcoords="offset points")
                labeled.add(key)
    else:
        unavailable(ax)
    ax.set(
        ylim=(0, 100),
        xlabel="Mean output tokens",
        ylabel="Accuracy (%)",
        title=prefix + "Accuracy vs output length",
    )
    save(fig, "accuracy_vs_output_tokens", points)
    (output / "figures.json").write_text(
        json.dumps(
            {
                "fixture": report["fixture"],
                "matplotlib_version": matplotlib.__version__,
                "plot_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "sources": report["sources"],
                "analysis_source_sha256": report["analysis_source_sha256"],
                "run_inputs": report["run_inputs"],
                "figure_data": data,
                "notes": report["notes"],
            },
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
