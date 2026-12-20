from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

WS = Path(__file__).resolve().parents[1]
GAZ_CSV = WS / "benchmarks/summary_gazebo/summary_metrics.csv"
HEADLESS_SUMMARY_CSV = WS / "benchmarks/summary/summary_metrics.csv"
OUT_PNG = WS / "benchmarks/summary/headless_vs_gazebo.png"

METRICS = [
    ("detection_rate_pct", "Detection Rate (%)"),
    ("peak_concentration", "Peak Concentration"),
    ("min_distance_m", "Min Distance (m)"),
    ("wall_residence_frac", "Wall Residence Frac"),
    ("tumble_count", "Tumble Count"),
    ("trap_events", "Trap Events"),
]


def load_metrics(path: Path) -> dict[str, dict[str, float]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing metrics CSV: {path}")
    rows: dict[str, dict[str, float]] = {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            scenario = row["scenario"].strip()
            rows[scenario] = {
                k: float(v)
                for k, v in row.items()
                if k != "scenario" and v is not None and v.strip() != ""
            }
    return rows


def main() -> None:
    gaz = load_metrics(GAZ_CSV)
    headless = load_metrics(HEADLESS_SUMMARY_CSV)

    scenarios = list(dict.fromkeys(list(headless.keys()) + list(gaz.keys())))

    print(
        f"{'Scenario':<20} {'Metric':<22} {'Headless':>10} {'Gazebo':>10} {'Delta':>10}"
    )
    print("-" * 76)
    for sc in scenarios:
        h_row = headless.get(sc, {})
        g_row = gaz.get(sc, {})
        for key, label in METRICS:
            hv = h_row.get(key, float("nan"))
            gv = g_row.get(key, float("nan"))
            delta = gv - hv if (np.isfinite(hv) and np.isfinite(gv)) else float("nan")
            print(f"{sc:<20} {label:<22} {hv:>10.3f} {gv:>10.3f} {delta:>+10.3f}")

    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "#f8fafc",
            "axes.edgecolor": "#334155",
            "axes.grid": True,
            "grid.color": "#cbd5e1",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "font.size": 10,
        }
    )

    fig, axes = plt.subplots(2, 3, figsize=(14, 7.8), constrained_layout=True)
    x = np.arange(len(scenarios))
    width = 0.36

    for ax, (key, title) in zip(axes.flat, METRICS):
        h_vals = [headless.get(sc, {}).get(key, 0.0) for sc in scenarios]
        g_vals = [gaz.get(sc, {}).get(key, 0.0) for sc in scenarios]

        bars_h = ax.bar(x - width / 2, h_vals, width, label="Headless", color="#0f766e")
        bars_g = ax.bar(x + width / 2, g_vals, width, label="Gazebo", color="#d97706")

        ax.set_title(title, fontweight="bold", color="#0f172a")
        ax.set_xticks(x)
        ax.set_xticklabels([s.replace("_", "\n") for s in scenarios], fontsize=9)
        ax.set_axisbelow(True)

        for bars in (bars_h, bars_g):
            for b in bars:
                val = b.get_height()
                fmt = f"{val:.0f}" if key in ("tumble_count", "trap_events") else f"{val:.2f}"
                ax.text(
                    b.get_x() + b.get_width() / 2,
                    val,
                    fmt,
                    ha="center",
                    va="bottom",
                    fontsize=8,
                    color="#1e293b",
                    fontweight="bold",
                )

    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False, fontsize=11)
    fig.suptitle(
        "Zeroth Review: Headless vs. Gazebo Benchmark Comparison",
        fontsize=14,
        fontweight="bold",
        color="#0f172a",
        y=1.04,
    )

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=200, bbox_inches="tight")
    print(f"\nSaved comparison plot: {OUT_PNG}")


if __name__ == "__main__":
    main()
