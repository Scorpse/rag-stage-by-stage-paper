"""Draws the two data figures and writes the table of all comparisons from the recorded differences. Usage: python make_figures.py FOLDER (with working.json and unseen.json)"""
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); W, U = (json.load(open(os.path.join(sys.argv[1], h + ".json"))) for h in ("working", "unseen"))
INK, SOFT = "#191919", "#666666"
plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix", "font.size": 9, "text.color": INK, "axes.labelcolor": INK, "xtick.color": SOFT, "ytick.color": INK, "pdf.fonttype": 42,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.edgecolor": "#bbbbbb"})
NAMES = {"reranker_bge-v2-m3": "BGE reranker", "reranker_granite-rr": "Granite reranker", "budget_3000": "Twice the passages", "search_dense+splade-pp": "SPLADE for BM25", "flow_second": "Second search",
         "flow_rounds": "Three rounds of search", "flow_agent": "Agent", "think_True": "Thinking", "flow_crag": "Corrective RAG", "flow_selfrag": "Self-RAG",
         "b1-thinking": "Thinking", "r3-granite": "Granite reranker", "p1-ten-passages": "Twice the passages", "p2-granite-ten": "Twice the passages", "l5-granite-crag": "Corrective RAG", "r4-granite-fast": "Granite reranker"}
ELSEWHERE = {("1", "search_dense+splade-pp"), ("2", "think_True"), ("3", "search_dense+splade-pp"), ("4", "budget_3000"), ("5", "search_dense+splade-pp"), ("6", "search_dense+splade-pp")}
KEPT = {("2", "think_True"), ("3", "reranker_granite-rr"), ("5", "flow_crag")}
STAGE = {"1": "ranking", "2": "finding", "3": "ranking", "4": "finding", "5": "answering", "6": "ranking"}
short = lambda m: m.split("+", 1)[1] if "base" in m.split("/")[1][:4] and "+" in m else m.split("/")[1]


def holm(ps):
    order, out, top = sorted(range(len(ps)), key=lambda i: ps[i]), [0] * len(ps), 0
    for n, i in enumerate(order): top = max(top, min(1, ps[i] * (len(ps) - n))); out[i] = top
    return out


def causes():
    parts = [("Right", ["right"], "#d9d9d9"), ("Not found", ["not found"], "#257de0"), ("Ranked too low", ["ranked too low"], "#f47230"), ("Wrong with the evidence there", ["wrong with the evidence there"], "#00b894"),
             ("Declined with the evidence there", ["declined with the evidence there"], "#f2a600"), ("Cut or failed", ["the reply was cut", "the setup failed"], "#ee7fac")]
    rows = [("Script: start", W, "qwen3-14b/base0"), ("+ thinking", W, "qwen3-14b/base1"), ("+ Granite reranker", W, "qwen3-14b/base2"), ("+ corrective RAG", W, "qwen3-14b/base3"), None,
            ("App: start", W, "app/b0-baseline-v3"), ("+ thinking, Granite", W, "app/r3-granite"), ("+ corrective RAG", W, "app/l5-granite-crag")]
    fig, ax = plt.subplots(figsize=(6.4, 2.75)); y = 0; ticks = []
    for r in rows:
        if r is None: y += .5; continue
        c, x = r[1]["causes"][r[2]]["chained"], 0; assert sum(c.values()) == 200
        for label, keys, colour in parts:
            v = sum(c[k] for k in keys)
            if v: ax.barh(y, v, left=x, height=.68, color=colour, edgecolor="white", linewidth=1.4)
            if v >= 7: ax.text(x + v / 2, y, str(v), ha="center", va="center", fontsize=8, color=INK)
            x += v
        ticks.append((y, r[0])); y += 1
    ax.set_yticks([t[0] for t in ticks], [t[1] for t in ticks]); ax.invert_yaxis(); ax.set_xlim(0, 200); ax.set_xlabel("Chained questions, working half (200)"); ax.tick_params(length=0)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=p[2]) for p in parts], [p[0] for p in parts], ncol=3, frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(.42, 1.0), handlelength=1, handleheight=1)
    fig.savefig(os.path.join(HERE, "fig_causes.pdf"), bbox_inches="tight"); plt.close(fig)


def forest():
    fig, ax = plt.subplots(figsize=(6.4, 6.4)); y = 0; ticks = []; last = None
    for p in W["pairs"]:
        r, s = p["round"], short(p["method"])
        if r != last:
            y += .9 if last else 0; ax.text(-31, y, "App, against the setup before" if r == "app" else "App without thinking, against its start" if r == "app2" else f"Round {r}: {STAGE[r]}", fontsize=8.5, color=INK, fontweight="bold", va="center", ha="left"); y += 1; last = r
        d, lo, hi, _ = (100 * v for v in p["chained"]); other = (r, s) in ELSEWHERE; colour, mark = ("#f47230", "D") if other else ("#00b894", "s") if r.startswith("app") else ("#257de0", "o")
        ax.plot([lo, hi], [y, y], color=colour, lw=1.8, solid_capstyle="round"); ax.plot(d, y, mark, ms=5.5, color=colour, mec="white", mew=.8)
        ax.text(23.5, y, f"{d:+.1f}".replace("-", "\u2212") + ("  kept" if (r, s) in KEPT else ""), fontsize=8, va="center", color=INK); name = NAMES[s]
        if s == "p2-granite-ten": name += " on Granite"
        if s == "l5-granite-crag": name += " on Granite"
        ticks.append((y, name)); y += 1
    ax.axvline(0, color="#888888", lw=.8); ax.set_yticks([t[0] for t in ticks], [t[1] for t in ticks]); ax.set_ylim(y, -1); ax.set_xlim(-31, 30); ax.set_xticks([-30, -20, -10, 0, 10, 20]); ax.grid(axis="x", color="#eeeeee", lw=.7); ax.set_axisbelow(True)
    ax.tick_params(length=0); ax.set_xlabel("Difference in right chained answers, percentage points (95% interval)")
    ax.legend([plt.Line2D([], [], marker="o", color="#257de0", lw=1.8, ms=5.5), plt.Line2D([], [], marker="D", color="#f47230", lw=1.8, ms=5.5), plt.Line2D([], [], marker="s", color="#00b894", lw=1.8, ms=5.5)], ["at the stage chosen by the count", "change elsewhere", "repeat in the app"], ncol=3, frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(.45, 1.0))
    fig.savefig(os.path.join(HERE, "fig_forest.pdf"), bbox_inches="tight"); plt.close(fig)


def table():
    out, rounds = [], {}
    for p in W["pairs"]: rounds.setdefault(p["round"], []).append(p)
    num = lambda v: "0.0" if abs(v) < .0005 else f"{100 * v:+.1f}".replace("-", "$-$").replace("+", "$+$"); pt = lambda v: "$<$0.001" if v < .001 else f"{v:.3f}"
    for r, ps in rounds.items():
        out.append(r"\multicolumn{7}{l}{\textit{%s}} \\" % ("The app's setups, each against the one it builds on (the two ranking methods corrected together)" if r == "app" else "The app without thinking, against its starting stack" if r == "app2" else f"Round {r}: {STAGE[r]}"))
        H = {k: holm([p[k][3] for p in ps]) for k in ("chained", "lookup", "absent")}
        if r == "app":                                       # only the two ranking methods were tried together there
            for k in H: x = [p[k][3] for p in ps]; H[k] = [x[0], *holm(x[1:3]), *x[3:]]
        for i, p in enumerate(ps):
            s = short(p["method"]); n = NAMES[s] + (r"\textsuperscript{e}" if (r, s) in ELSEWHERE else "") + (" on Granite" if s in ("p2-granite-ten", "l5-granite-crag") else "")
            if (r, s) in KEPT: n = r"\textbf{%s}" % n
            out.append(r"\quad " + n + " & " + " & ".join(f"{num(p[k][0])} ({num(p[k][1])} to {num(p[k][2])}) & {pt(H[k][i])}" for k in ("chained", "lookup", "absent")) + r" \\")
    open(os.path.join(HERE, "tab_all.tex"), "w", encoding="ascii").write("\n".join([r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule", r" & Chained & $p$ & Lookup & $p$ & Absent & $p$ \\", r"\midrule", *out, r"\bottomrule", r"\end{tabular}"]) + "\n")


causes(); forest(); table()
