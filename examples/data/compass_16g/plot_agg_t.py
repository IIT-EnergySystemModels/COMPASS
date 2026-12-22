"""Regenerate the original teaching figure from the committed AGG-T CSVs."""
from pathlib import Path
import csv

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "compass-agg-t"})
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
DATA = HERE / "variants/16G-AGG-T"
OUT = HERE.parents[2] / "chapters/10-trade-off-modelling/figures/agg-t-reconstruction.svg"


def load(name):
    with (DATA / name).open(newline="") as f:
        return list(csv.DictReader(f))


profiles = {(r["method"], int(r["step"])):
            float(r["demand_MW"])-float(r["wind_MW"])-float(r["solar_MW"])
            for r in load("profiles.csv")}
mapped = {(r["method"], int(r["source_interval"][1:])):
          profiles[r["method"], int(r["step"])] for r in load("mapping.csv")}
hours = list(range(1, 169))
peak = max(mapped["hourly", h] for h in hours)

panels = [
    ("Demand-ranked load levels (3 steps)", [("load_levels", "3 load levels", "#C05A31")]),
    ("Chronological reduction (56 steps)", [("average_3h", "3-hour means", "#007D8A"),
                                             ("adaptive_segments", "adaptive segments", "#B7508D")]),
    ("Two representative days (48 steps)", [("centroid_days", "centroid days", "#007D8A"),
                                             ("medoid_days", "medoid days", "#B7508D")]),
    ("Two centroid days + exact scarcity day (72 steps)",
     [("extreme_plus_centroids", "peak day retained", "#007D8A")]),
]
fig, axes = plt.subplots(4, 1, figsize=(12.0, 8.3), sharex=True, sharey=True)
for ax, (title, lines) in zip(axes, panels):
    ax.plot(hours, [mapped["hourly", h] for h in hours], label="full hourly",
            color="#45484D", lw=1.3, alpha=0.8)
    for method, label, color in lines:
        ax.step(hours, [mapped[method, h] for h in hours], where="mid",
                color=color, label=label, lw=1.4, alpha=0.9)
    ax.axhline(peak, linestyle=":", color="#65696E", lw=0.8)
    ax.set_title(title, loc="left", fontsize=10.5, fontweight="bold")
    for x in range(24, 168, 24):
        ax.axvline(x+0.5, color="#DEE2E5", lw=0.65, zorder=0)
    ax.grid(axis="y", color="#EAECEE", linewidth=0.65)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="center left", bbox_to_anchor=(1.005, 0.5), fontsize=8.5, frameon=False)
    ax.set_xlim(1, 168)
    ax.tick_params(labelsize=9)
axes[-1].set_xticks([12.5+24*i for i in range(7)], [f"Day {i+1}" for i in range(7)])
axes[-1].set_xlabel("Original week's chronological day")
fig.supylabel("Residual demand (MW): demand − wind − solar", fontsize=11)
fig.tight_layout(pad=1.4, rect=(0.02, 0.0, 1, 1))
OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT, metadata={"Date": None})
