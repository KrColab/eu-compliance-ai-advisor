"""
generate_graph_image.py - Generuje PNG diagram LangGraph architektúry pre Úroveň 2.
Uloží ako: eval/multi_agent_graph.png
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch


def draw_graph():
    os.makedirs("eval", exist_ok=True)

    fig, ax = plt.subplots(figsize=(13, 5.5), dpi=150)
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 6)
    ax.axis("off")

    fig.patch.set_facecolor("#f5f7fa")
    ax.set_facecolor("#f5f7fa")

    # ── Uzly: (cx, cy, w, h, label1, label2, fc, ec)
    N = {
        "start":    (1.3,  3.5, 1.6,  0.9,  "START",    "(Query)",        "#27ae60", "#1a7a40"),
        "planner":  (4.2,  3.5, 2.1,  1.1,  "PLANNER",  "(node_planner)", "#2980b9", "#1a5f8a"),
        "executor": (7.4,  3.5, 2.1,  1.1,  "EXECUTOR", "(node_executor)","#2c3e50", "#1a252f"),
        "critic":   (10.6, 3.5, 2.1,  1.1,  "CRITIC",   "(node_critic)",  "#c0392b", "#8e1c1c"),
        "end":      (10.6, 1.2, 1.9,  0.9,  "END",      "(Final JSON)",   "#27ae60", "#1a7a40"),
    }

    # Kresli boxy
    for k, (cx, cy, w, h, l1, l2, fc, ec) in N.items():
        rect = FancyBboxPatch(
            (cx - w/2, cy - h/2), w, h,
            boxstyle="round,pad=0.12",
            linewidth=2.2, edgecolor=ec, facecolor=fc
        )
        ax.add_patch(rect)
        ax.text(cx, cy + 0.14, l1, ha="center", va="center",
                color="white", fontweight="bold", fontsize=11.5)
        ax.text(cx, cy - 0.17, l2, ha="center", va="center",
                color="white", fontsize=8.5, alpha=0.88)

    # Pomocné: okraje boxov
    def r(k): return N[k][0] + N[k][2]/2   # right edge cx
    def l(k): return N[k][0] - N[k][2]/2   # left edge cx
    def t(k): return N[k][1] + N[k][3]/2   # top edge cy
    def b(k): return N[k][1] - N[k][3]/2   # bottom edge cy
    def cx(k): return N[k][0]
    def cy(k): return N[k][1]

    # Štýl šípky
    def arrow(x1, y1, x2, y2, conn=None, color="#555e6e"):
        props = dict(
            arrowstyle="->,head_length=0.3,head_width=0.2",
            color=color, lw=2.0,
            shrinkA=0, shrinkB=0
        )
        if conn:
            props["connectionstyle"] = conn
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=props)

    def lbl(x, y, text, bg="#ffffff", fc_txt="#2c3e50"):
        ax.text(x, y, text, ha="center", va="center",
                fontsize=8.5, color=fc_txt, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.28", facecolor=bg,
                          edgecolor="#bdc3c7", linewidth=1.1, alpha=0.96))

    # ── START → PLANNER  (pravý okraj → ľavý okraj, rovná čiara)
    arrow(r("start"), cy("start"), l("planner"), cy("planner"))

    # ── PLANNER → EXECUTOR
    arrow(r("planner"), cy("planner"), l("executor"), cy("executor"))
    lbl((r("planner") + l("executor")) / 2, cy("planner") + 0.42, "Plan")

    # ── EXECUTOR → CRITIC
    arrow(r("executor"), cy("executor"), l("critic"), cy("critic"))
    lbl((r("executor") + l("critic")) / 2, cy("executor") + 0.42, "Draft")

    # ── CRITIC → END (vertikálne nadol)
    arrow(cx("critic"), b("critic"), cx("end"), t("end"), color="#27ae60")
    lbl(cx("critic") + 1.1, (b("critic") + t("end")) / 2, "Verdict: OK", "#eafaf1", "#1a7a40")

    # ── CRITIC → PLANNER  (oblúk DOLU pod boxmi)
    # Zacíname od spodného okraja Critika, končíme na spodnom okraji Plannera
    # Používame bod trochu vľavo od stredu Plannera aby šípka neprerážala box
    arrow(
        cx("critic"),  b("critic") + 0.02,
        cx("planner") + 0.3, b("planner") + 0.02,
        conn="arc3,rad=-0.38",
        color="#c0392b"
    )
    lbl(
        (cx("critic") + cx("planner")) / 2,
        b("planner") - 0.72,
        "Verdict: REPLAN  (max 2×)",
        "#fdf2f2", "#8e1c1c"
    )

    # ── Titulok
    ax.text(6.5, 5.55,
            "Multi-Agent Architecture: Planner → Executor → Critic",
            ha="center", va="center", fontsize=13, fontweight="bold", color="#1a252f")
    ax.text(6.5, 5.05,
            "LangGraph StateGraph  ·  Úroveň 2 (Časť C.1)",
            ha="center", va="center", fontsize=9, color="#7f8c8d")

    plt.tight_layout(pad=0.3)
    out = "eval/multi_agent_graph.png"
    fig.savefig(out, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    print(f"✓ Diagram uložený: {out}")


if __name__ == "__main__":
    draw_graph()
