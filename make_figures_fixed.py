import json, os, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
s = json.load(open(f"{HERE}/results/final_summary_fixed.json"))["means"]
SC = ["S1", "S2", "S3", "S4", "S5"]; MM = ["B1", "B2", "B3", "P"]
LBL = {"B1": "B1 fixed-time", "B2": "B2 actuated", "B3": "B3 reactive lane", "P": "Proposed"}
C = {"B1": "#9aa0a6", "B2": "#4c78a8", "B3": "#f58518", "P": "#54a24b"}
os.makedirs(f"{HERE}/figures_fixed", exist_ok=True)


def grouped(metric, ylab, title, fname, logy=False):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    w, x = 0.2, np.arange(len(SC))
    for i, m in enumerate(MM):
        mu = [s.get(f"{sc}|{m}|{metric}", [np.nan, 0, 0])[0] for sc in SC]
        er = [s.get(f"{sc}|{m}|{metric}", [np.nan, 0, 0])[1] for sc in SC]
        ax.bar(x + (i - 1.5) * w, mu, w, yerr=er, capsize=3, label=LBL[m], color=C[m])
    if logy: ax.set_yscale("log")
    ax.set_xticks(x); ax.set_xticklabels(SC); ax.set_ylabel(ylab); ax.set_title(title)
    ax.legend(fontsize=8, frameon=False); ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.grid(True, alpha=.3); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(f"{HERE}/figures_fixed/{fname}", dpi=150); plt.close(fig)


grouped("delay_all", "Mean delay per vehicle (s)",
        "Mean delay by scenario and method (n=10 seeds, 95% CI, log scale)", "fig1_delay.png", True)
grouped("queue_mean_heavy", "Mean queue, heavier direction (m)",
        "Mean peak-direction queue (n=10 seeds, 95% CI)", "fig2_queue.png")
grouped("throughput", "Vehicles completed", "Throughput (n=10 seeds, 95% CI)", "fig3_throughput.png")

# Proposed vs B2 and B3, percentage change in delay
fig, ax = plt.subplots(figsize=(8, 4.2))
p = json.load(open(f"{HERE}/results/final_summary_fixed.json"))["paired"]
x = np.arange(len(SC))
for i, (b, c) in enumerate([("B2", "#4c78a8"), ("B3", "#f58518")]):
    v = [p[f"{sc}|P_vs_{b}|delay_all"]["pct_change"] for sc in SC]
    ax.bar(x + (i - .5) * .35, v, .35, label=f"Proposed vs {b}", color=c)
ax.axhline(0, color="#333", lw=1)
ax.axhline(-10, color="#c00", lw=1, ls="--", label="target: 10% below")
ax.set_xticks(x); ax.set_xticklabels(SC); ax.set_ylabel("Change in mean delay (%)")
ax.set_title("Proposed vs adaptive baselines (negative is better)")
ax.legend(fontsize=8, frameon=False); ax.spines[["top", "right"]].set_visible(False)
ax.yaxis.grid(True, alpha=.3); ax.set_axisbelow(True)
fig.tight_layout(); fig.savefig(f"{HERE}/figures_fixed/fig4_proposed_vs_adaptive.png", dpi=150); plt.close(fig)

# forecast error
f = json.load(open(f"{HERE}/results/forecast_results.json"))
fig, ax = plt.subplots(figsize=(6.5, 4))
names = ["Selected GRU", "Last interval", "Historical avg"]
vals = [f["selected"]["test"]["MAE"], f["baselines"]["last_interval"]["MAE"],
        f["baselines"]["historical_average"]["MAE"]]
ax.bar(names, vals, color=["#54a24b", "#9aa0a6", "#9aa0a6"])
for i, v in enumerate(vals): ax.text(i, v, f" {v:.0f}", ha="center", va="bottom", fontsize=9)
ax.set_ylabel("MAE (veh/h)"); ax.set_title("15-minute forecast error, test seeds 236-245")
ax.spines[["top", "right"]].set_visible(False); ax.yaxis.grid(True, alpha=.3); ax.set_axisbelow(True)
fig.tight_layout(); fig.savefig(f"{HERE}/figures_fixed/fig5_forecast_error.png", dpi=150); plt.close(fig)
print("figures written")
