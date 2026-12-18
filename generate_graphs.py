"""
generate_graphs.py — Generuje 2 grafy pre report (Aktivitka č. 3).

Graf 1: Porovnanie latencií systémov S0 / S1 / S2 (stĺpcový, podľa typu otázky)
Graf 2: Ablačné štúdie — Faithfulness a Relevance (skupinový stĺpcový)

Výstup: eval/graph_latency.png, eval/graph_ablation.png
"""
import json
import matplotlib
matplotlib.use("Agg")  # bez GUI — funguje aj bez displeja
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

RESULTS_FILE  = "eval/results.json"
ABLATION_FILE = "eval/level2_ablation.json"
OUT_DIR       = "eval"

# ── Štýl ──────────────────────────────────────────────────────────────────
plt.rcParams.update({
    "figure.dpi": 150,
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
})

COLORS = {"S0": "#e67e22", "S1": "#2ecc71", "S2": "#3498db"}

# ── Graf 1: Latencia S0 / S1 / S2 ─────────────────────────────────────────
def plot_latency():
    with open(RESULTS_FILE) as f:
        results = json.load(f)

    ids      = [r["id"] for r in results]
    s0_lats  = [r["S0"]["latency"] for r in results]
    s1_lats  = [r["S1"]["latency"] for r in results]
    s2_lats  = [r["S2"]["latency"] for r in results]
    types    = [r["type"] for r in results]

    x = np.arange(len(ids))
    w = 0.26

    fig, ax = plt.subplots(figsize=(13, 5))
    b0 = ax.bar(x - w,   s0_lats, w, label="S0 – čistý LLM",    color=COLORS["S0"], alpha=0.88)
    b1 = ax.bar(x,        s1_lats, w, label="S1 – jednoduchý RAG", color=COLORS["S1"], alpha=0.88)
    b2 = ax.bar(x + w,   s2_lats, w, label="S2 – plný agent",    color=COLORS["S2"], alpha=0.88)

    # Farebné popisky typov otázok
    type_colors = {"answerable": "#27ae60", "unanswerable": "#e74c3c",
                   "multi-hop": "#8e44ad", "adversarial": "#c0392b"}
    ax.set_xticks(x)
    ax.set_xticklabels(
        [f"{qid}\n({qtype[:3]})" for qid, qtype in zip(ids, types)],
        fontsize=9
    )

    # Priemery ako horizontálne čiary
    ax.axhline(np.mean(s0_lats), color=COLORS["S0"], linestyle=":", linewidth=1.5,
               label=f"S0 priemer ({np.mean(s0_lats):.0f}s)")
    ax.axhline(np.mean(s1_lats), color=COLORS["S1"], linestyle=":", linewidth=1.5,
               label=f"S1 priemer ({np.mean(s1_lats):.0f}s)")
    ax.axhline(np.mean(s2_lats), color=COLORS["S2"], linestyle=":", linewidth=1.5,
               label=f"S2 priemer ({np.mean(s2_lats):.0f}s)")

    ax.set_ylabel("Latencia (sekundy)")
    ax.set_xlabel("Testovacia otázka  (ans=answerable, una=unanswerable, mul=multi-hop, adv=adversarial)")
    ax.set_title("Graf 1 – Porovnanie latencií systémov S0 / S1 / S2", fontweight="bold", pad=12)
    ax.legend(fontsize=9, ncol=3)
    fig.tight_layout()
    path = f"{OUT_DIR}/graph_latency.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✓ Uložený: {path}")

# ── Graf 2: Ablačné štúdie ─────────────────────────────────────────────────
def plot_ablation():
    with open(ABLATION_FILE) as f:
        ablation = json.load(f)

    labels       = [r["variant"] for r in ablation]
    faithfulness = [r["faithfulness"] for r in ablation]
    relevance    = [r["relevance"]    for r in ablation]

    x = np.arange(len(labels))
    w = 0.35

    fig, ax = plt.subplots(figsize=(9, 5))
    bars_f = ax.bar(x - w/2, faithfulness, w, label="Faithfulness",
                    color="#3498db", alpha=0.88)
    bars_r = ax.bar(x + w/2, relevance,    w, label="Relevance",
                    color="#e74c3c", alpha=0.88)

    # Hodnoty nad stĺpcami
    for bar in bars_f:
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                f"{bar.get_height():.2f}", ha="center", va="bottom", fontsize=9)
    for bar in bars_r:
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                f"{bar.get_height():.2f}", ha="center", va="bottom", fontsize=9)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=10, rotation=15, ha="right")
    ax.set_ylim(0, 1.0)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0))
    ax.set_ylabel("Skóre")
    ax.set_title("Graf 2 – Ablačné štúdie: Faithfulness a Relevance", fontweight="bold", pad=12)
    ax.legend(fontsize=10)

    # Zvýraznenie poklesu bez rerankera
    ax.axvline(x=1, color="gray", linestyle="--", linewidth=0.8, alpha=0.5)

    fig.tight_layout()
    path = f"{OUT_DIR}/graph_ablation.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✓ Uložený: {path}")


if __name__ == "__main__":
    print("Generujem grafy pre report...")
    plot_latency()
    plot_ablation()
    print("Hotovo! Grafy uložené do eval/")
