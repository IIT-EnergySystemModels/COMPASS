"""Plot the original-grid line utilisation from build_agg_n.py outputs."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
DEST = HERE.parents[2] / "chapters/10-trade-off-modelling/figures/agg-n-replay.svg"
with (HERE/"variants/16G-AGG-N/flows.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
names = list(dict.fromkeys(row["method"] for row in rows))
labels = ["Full DC reference", "Copperplate", "Two zones: summed ratings",
          "Two zones: calibrated limit", "Kron: equivalent limit only", "Kron: original limits"]
assert names == labels
matplotlib.rcParams.update({"font.size": 11, "svg.fonttype": "none", "svg.hashsalt": "COMPASS-AGG-N"})
fig, axes = plt.subplots(1, 3, figsize=(11, 4.4), sharey=True, sharex=True)
y = np.arange(len(names))
for ax, line in zip(axes, ("AB", "AC", "BC")):
    records = [r for r in rows if r["line"] == line]
    utilisation = [100*abs(float(r["replay_flow_MW"]))/float(r["rating_MW"]) for r in records]
    ax.barh(y, utilisation, color=["#c55232" if v > 100.00001 else "#287b91" for v in utilisation],
            height=.56)
    ax.axvline(100, color="#262626", linestyle="--", linewidth=1.1)
    for pos, val in zip(y, utilisation):
        ax.text(val+2, pos, f"{val:.0f}%", va="center", fontsize=9)
    ax.set_title(f"{line}  |  {float(records[0]['rating_MW']):,.0f} MW", fontsize=11, weight="bold")
    ax.set_xlim(0, 168)
    ax.set_xticks([0, 50, 100, 150])
    ax.set_xticklabels(["0%", "50%", "100%", "150%"])
    ax.grid(axis="x", alpha=.19)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
axes[0].set_yticks(y, labels)
axes[0].invert_yaxis()
fig.suptitle("Original-grid line utilisation after replay", fontsize=14, weight="bold")
fig.supxlabel("Absolute flow / original rating   •   dashed line = physical limit", fontsize=11)
fig.subplots_adjust(left=.28, right=.98, top=.84, bottom=.15, wspace=.19)
DEST.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(DEST, metadata={"Date": None})
