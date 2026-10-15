"""Figures for the Kaggle write-up. Run from the repo root: python writeup/make_figs.py"""
import csv, os, re, sys
from datetime import datetime
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "writeup", "figs")
os.makedirs(OUT, exist_ok=True)

SURF, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#8a8984", "#e6e5e1"
S = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
NEUTRAL = "#b9b8b2"

plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": GRID,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.titlesize": 14, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "axes.titlelocation": "left", "axes.titlepad": 14,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "legend.frameon": False, "axes.axisbelow": True, "text.parse_math": False,
})


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=160, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


# ---------------------------------------------------------------- 1 pipeline
def pipeline():
    fig, ax = plt.subplots(figsize=(12, 3.3))
    ax.axis("off"); ax.set_xlim(0, 12); ax.set_ylim(0, 3.3)
    steps = [
        ("Pull replays", "top-team games\n10.3k seat-games"),
        ("Exact re-sim", "fastsim replay;\nmoney must match"),
        ("Tensorize", "int8 grids\n+ globals"),
        ("Train BC", "unit + market\nheads"),
        ("Calibrate", "per-key market\nthresholds"),
        ("Package", "one main.py,\nfp16 numpy net"),
        ("Gate", "GPU gauntlet +\npinned worlds"),
    ]
    w, gap = 1.5, 0.2
    for i, (t, sub) in enumerate(steps):
        x = 0.1 + i * (w + gap)
        col = S[0] if i == 3 else (S[2] if i == 6 else "#dfe9f6")
        tc = "white" if i in (3, 6) else INK
        ax.add_patch(FancyBboxPatch((x, 1.15), w, 1.25, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc=col, ec="none"))
        ax.text(x + w / 2, 2.05, t, ha="center", va="center", fontsize=10.5, fontweight="bold", color=tc)
        ax.text(x + w / 2, 1.55, sub, ha="center", va="center", fontsize=7.6, color=tc if i in (3, 6) else INK2)
        if i < len(steps) - 1:
            ax.annotate("", xy=(x + w + gap - 0.02, 1.78), xytext=(x + w + 0.02, 1.78),
                        arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.4))
    ax.text(0.1, 2.95, "Closed-loop behavioural cloning pipeline", fontsize=14, fontweight="bold", color=INK)
    ax.annotate("", xy=(0.1 + 3 * (w + gap) + w / 2, 1.1), xytext=(0.1 + 6 * (w + gap) + w / 2, 1.1),
                arrowprops=dict(arrowstyle="-|>", color=S[1], lw=1.4, connectionstyle="arc3,rad=-0.25"))
    ax.text(0.1 + 4.5 * (w + gap) + w / 2, 0.38, "fine-tune on the teams/versions the gate says matter (e.g. DSM tomato-always)",
            ha="center", fontsize=9, color=S[1])
    save(fig, "01_pipeline.png")


# ---------------------------------------------------------------- 2 training curves on the 5070
def parse_out(name):
    rows = []
    for line in open(os.path.join(ROOT, "submissions", "submission_67", "models", name + ".out")):
        m = re.match(r"ep (\d+).*val lu ([\d.]+).*uacc ([\d.]+).*?(\d+)s\s*$", line)
        if m:
            rows.append((int(m.group(1)), float(m.group(2)), float(m.group(3)), int(m.group(4))))
    head = open(os.path.join(ROOT, "submissions", "submission_67", "models", name + ".out")).readline()
    turns = int(re.search(r"(\d+) turns", head).group(1))
    return rows, turns


MODELS = [  # name, label, color
    ("v1", "v1  CNN 128x6, DSM only", S[0]),
    ("v2", "v2  + carried-goods features", S[2]),
    ("v3", "v3  CNN 160x8, 20 ep", S[6]),
    ("v4", "v4  top-20 teams, style slot", S[1]),
    ("v4d", "v4d  v4 -> DSM fine-tune", S[3]),
]


def curves():
    fig, ax = plt.subplots(figsize=(9, 5))
    for name, lab, c in MODELS:
        rows, _ = parse_out(name)
        x = [r[3] / 3600 for r in rows]; y = [r[1] for r in rows]
        if name == "v4d":
            off = parse_out("v4")[0][-1][3] / 3600
            x = [off + v for v in x]
        ax.plot(x, y, color=c, lw=2, marker="o", ms=4)
        ax.lines[-1].set_label(lab)
    ax.set_ylim(0.2, 0.5)
    ax.set_xlabel("wall-clock hours on one RTX 5070 (12 GB)")
    ax.set_ylabel("held-out unit cross-entropy")
    ax.set_title("CNN clone generations: validation loss vs training time")
    ax.set_xlim(0, 2.4)
    ax.legend(loc="upper right", fontsize=9.5)
    ax.text(0, -0.17, "v4 is trained on 3x more (mixed-team) data, so its loss on all-team val is not comparable to DSM-only val; "
            "v4d continues from v4.", transform=ax.transAxes, fontsize=8.5, color=MUTED)
    save(fig, "02_training_curves_5070.png")


def train_time():
    items = []
    for name, lab, c in MODELS + [("v2x", "v2x  relabelled no-ops", S[4])]:
        rows, turns = parse_out(name)
        items.append((lab.split("  ")[0], rows[-1][3] / 60, len(rows), turns))
    items.append(("dsmT", 3.5, 3, None))
    fig, ax = plt.subplots(figsize=(9, 4.6))
    names = [i[0] for i in items]
    mins = [i[1] for i in items]
    cols = [S[0]] * 6 + [S[2]]
    ax.barh(names, mins, color=cols, height=0.62)
    ax.invert_yaxis()
    for i, (n, m, ep, t) in enumerate(items):
        txt = f"{m:,.0f} min  ·  {ep} ep" + (f"  ·  {t/1e6:.1f}M turns" if t else "  ·  219 games")
        ax.text(m + 2, i, txt, va="center", fontsize=9.5, color=INK2)
    ax.set_xlabel("minutes on one RTX 5070")
    ax.set_xlim(0, 150)
    ax.grid(axis="y", visible=False)
    ax.set_title("Training cost per model (all on the home GPU)")
    ax.text(0, -0.2, "Blue: from-scratch CNN clones (~2.5 min/epoch per 1.1M turns).  Green: DSM-tomato fine-tune of worker_hybrid "
            "(the final submissions are this recipe at 3 and 6 epochs).", transform=ax.transAxes, fontsize=8.5, color=MUTED)
    save(fig, "03_train_time_5070.png")


# ---------------------------------------------------------------- 4 architecture sweep
def arch():
    data = [("CNN (per-turn)", 0.315, None), ("CNN + previous action", 0.303, None),
            ("GRU / Transformer over history\n(4 variants)", 0.299, 0.304),
            ("ViT over 100 tile tokens", 0.273, None), ("ViT + temporal tf64", 0.269, None)]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for i, (n, lo, hi) in enumerate(data):
        c = S[0] if n.startswith("ViT") else MUTED
        if hi:
            ax.plot([lo, hi], [i, i], color=c, lw=6, solid_capstyle="round")
            ax.text(hi + 0.0015, i, f"{lo:.3f}-{hi:.3f}", va="center", fontsize=10, color=INK2)
        else:
            ax.plot([lo], [i], "o", ms=10, color=c)
            ax.text(lo + 0.0015, i, f"{lo:.3f}", va="center", fontsize=10, color=INK2)
    ax.set_yticks(range(len(data))); ax.set_yticklabels([d[0] for d in data])
    ax.invert_yaxis(); ax.set_xlim(0.26, 0.325)
    ax.set_xlabel("held-out unit cross-entropy, lower is better (same data4, features, heads, 12 epochs)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Spatial attention beats temporal context")
    save(fig, "04_arch_sweep.png")


# ---------------------------------------------------------------- 5 incumbent chain
def chain():
    rows = [  # build, opponent, margin $k, ci, wins text
        ("v2f  CNN clone", "sub 66 (hand-built)", 19.6, None, "24/24"),
        ("vit  ViT trunk", "v4df", 3.5, 0.8, "21/24"),
        ("vit2  refreshed data", "vit", 1.0, 0.4, "8/12 worlds"),
        ("worker_hybrid", "vit2", 2.2, None, "13/14 seeds"),
        ("whyb_R4  tomato wrapper", "whyb (ladder worlds)", 0.93, 0.49, "+7/-0 flips"),
        ("dsmT_R4a  DSM-tomato FT", "whyb_R4", 1.17, 0.78, "61% h2h"),
        ("dsmT6e_R4a  6-epoch FT", "whyb_R4", 1.6, 0.9, "70% h2h"),
    ]
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    y = range(len(rows))
    ax.barh([r[0] for r in rows], [r[2] for r in rows], color=[S[1]] + [S[0]] * 6, height=0.6)
    for i, r in enumerate(rows):
        if r[3]:
            ax.errorbar(r[2], i, xerr=r[3], color=INK2, lw=1.2, capsize=3)
    ax.invert_yaxis()
    ax.set_xscale("symlog", linthresh=2)
    ax.set_xticks([0, 1, 2, 5, 10, 20]); ax.set_xticklabels(["0", "1", "2", "5", "10", "20"])
    for i, r in enumerate(rows):
        ax.text(r[2] * 1.12 + (r[3] or 0) + 0.1, i, f"+${r[2]:.1f}k vs {r[1]}  ({r[4]})", va="center", fontsize=9, color=INK2)
    ax.set_xlim(0, 80)
    ax.set_xlabel("mean margin per game vs previous incumbent, $k (symlog; bars = ±1 s.e. where measured)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Each submission had to beat the one before it")
    save(fig, "05_incumbent_chain.png")


# ---------------------------------------------------------------- 6 ladder score history
def ladder():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "writeup", "subs.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    pts = []
    for r in rows:
        try:
            s = float(r["publicScore"])
        except ValueError:
            continue
        if s < 1000:
            continue
        d = datetime.strptime(r["date"][:16], "%Y-%m-%d %H:%M")
        bc = r["description"].lower().startswith("sub67") or "bc" in r["description"].lower()
        pts.append((d, s, bc))
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for bc, c, lab in ((False, NEUTRAL, "rules / planners / RL sale-timing (subs 11-66)"),
                       (True, S[0], "behavioural-clone family (sub 67)")):
        p = [q for q in pts if q[2] == bc]
        ax.scatter([q[0] for q in p], [q[1] for q in p], s=46, color=c, edgecolor=SURF, linewidth=1.5, label=lab, zorder=3)
    best = max(pts, key=lambda q: q[1] if q[2] else 0)
    ax.annotate("dsmT6e_R4a  2807.4", (best[0], best[1]), xytext=(-150, 14),
                textcoords="offset points", fontsize=9.5, color=INK, arrowprops=dict(arrowstyle="-", color=MUTED))
    first = min((q for q in pts if q[2]), key=lambda q: q[0])
    ax.axvline(first[0], color=S[0], lw=1, ls=(0, (3, 3)))
    ax.text(first[0], 1650, "  first BC clone\n  (09-27)", fontsize=9, color=S[0], va="bottom")
    ax.set_ylabel("ladder score (frozen when a sub is evicted)")
    ax.set_title("Ladder score of every submission")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=9.5)
    import matplotlib.dates as md
    ax.xaxis.set_major_formatter(md.DateFormatter("%m-%d"))
    ax.text(0, -0.26, "Scores of evicted subs freeze at the field strength of their time, so early points are not directly comparable with late ones.",
            transform=ax.transAxes, fontsize=8.5, color=MUTED)
    save(fig, "06_ladder_history.png")


# ---------------------------------------------------------------- 7 tomato gap
def tomato():
    fig, ax = plt.subplots(figsize=(8, 3.2))
    labels = ["Tomato", "All other products"]
    vals = [-7.2, 2.9]
    ax.barh(labels, vals, color=[S[7], S[2]], height=0.55)
    ax.axvline(0, color=INK2, lw=1)
    ax.text(-7.2, 0, "  -$7.2k  (they sell ~68 units at ~$113; we sold 0)", va="center", ha="left", color="white", fontsize=9.5)
    ax.text(2.9 + 0.2, 1, "+$2.9k", va="center", color=INK2, fontsize=10)
    ax.invert_yaxis(); ax.set_xlim(-8, 5)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("our net margin per game, $k  (86 ladder games vs the ~2800 tier)")
    ax.set_title("Where we lost to the top tier: one crop")
    save(fig, "07_tomato_gap.png")


# ---------------------------------------------------------------- 8 clone fixes
def fixes():
    fig, ax = plt.subplots(figsize=(8, 3.6))
    labels = ["first build\n(argmax decode)", "+ calibrated\nthresholds\n+ sell clamp\n(2 epochs)",
              "v1e9\n(9 epochs)", "v2f", "DSM itself\n(recorded)"]
    vals = [0.1, 75.6, 115.2, 124.0, 109.2]
    cols = [S[7], S[3], S[0], S[0], NEUTRAL]
    ax.bar(range(5), vals, color=cols, width=0.62)
    for i, v in enumerate(vals):
        ax.text(i, v + 2.5, f"${v:,.1f}k", ha="center", fontsize=10, color=INK2)
    ax.set_xticks(range(5)); ax.set_xticklabels(labels, fontsize=8.6)
    ax.set_ylabel("money at season end, $k")
    ax.set_ylim(0, 140); ax.grid(axis="x", visible=False)
    ax.set_title("Same network, different decoder: $0 -> beats the teacher")
    ax.text(0, -0.4, "Fidelity test: clone dropped into DSM's own recorded worlds vs the recorded opponent (8 hold-out games of DSM sub 56541087;\nthe 2-epoch bar is from an earlier run of the same test).",
            transform=ax.transAxes, fontsize=8.3, color=MUTED, va="top")
    save(fig, "08_decoder_fixes.png")


# ---------------------------------------------------------------- 9 model architecture (worker_hybrid)
def model_arch():
    fig, ax = plt.subplots(figsize=(13, 7.2))
    ax.axis("off"); ax.set_xlim(0, 13); ax.set_ylim(0, 7.2)
    LIGHT, BLUEL, GREENL, ORANGEL = "#eceae4", "#dfe9f6", "#dcf1e8", "#fbe5da"

    def box(x, y, w, h, title, sub="", fc=LIGHT, tc=INK, sc=INK2, ts=10.5, ss=8.4):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1", fc=fc, ec="none"))
        if sub:
            ax.text(x + w / 2, y + h - 0.27, title, ha="center", va="center", fontsize=ts, fontweight="bold", color=tc)
            ax.text(x + w / 2, y + (h - 0.42) / 2, sub, ha="center", va="center", fontsize=ss, color=sc, linespacing=1.35)
        else:
            ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=ts, fontweight="bold", color=tc)

    def arrow(x0, y0, x1, y1, c=MUTED, rad=0.0):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="-|>", color=c, lw=1.3, connectionstyle=f"arc3,rad={rad}"))

    ax.text(0.1, 6.95, "worker_hybrid: the network behind the final submissions", fontsize=14, fontweight="bold", color=INK)
    ax.text(0.1, 6.6, "One forward pass per turn scores every unit's action and the whole market order; "
            "trained in PyTorch, shipped as an fp16 numpy forward pass inside main.py.", fontsize=9, color=MUTED)

    # inputs
    ax.text(0.15, 6.1, "INPUTS", fontsize=9, fontweight="bold", color=MUTED)
    box(0.1, 4.45, 2.6, 1.5, "Farm grid 10×10", "tile class emb 16\nopp. tile class emb 8\n12 numeric (age, yield, care...)\n+ x,y coords  = 38 ch")
    box(0.1, 2.85, 2.6, 1.3, "Global vector", "day, hour, cash, shed, seeds,\nprices, market inv, shops,\nstyle slot -> Linear 64")
    box(0.1, 1.15, 2.6, 1.4, "Units (<=16)", "farmer + hired hands:\nid emb 16, x,y,\ninventory (12 items, lin+log)")

    # hybrid local conv
    box(3.15, 4.55, 2.0, 1.3, "Local conv", "3x3 38->64->38\nresidual", fc=BLUEL)
    arrow(2.7, 5.2, 3.15, 5.2)

    # token builder
    box(5.6, 1.15, 2.4, 4.7, "", fc=BLUEL)
    ax.text(6.8, 5.6, "Token sequence", ha="center", fontsize=10.5, fontweight="bold", color=INK)
    toks = [("1 global token", 4.85, S[3]), ("100 tile tokens\nLinear 38->256 + pos", 3.65, S[0]),
            ("<=16 worker tokens\nLinear(unit) + its tile\ntoken + type emb", 1.45, S[2])]
    for t, y, c in toks:
        h = 0.55 if y > 4.5 else (1.0 if y > 3 else 1.25)
        ax.add_patch(FancyBboxPatch((5.8, y), 2.0, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=SURF, ec=c, lw=1.6))
        ax.text(6.8, y + h / 2, t, ha="center", va="center", fontsize=8.4, color=INK, linespacing=1.3)
    arrow(5.15, 5.2, 5.8, 4.2)
    arrow(2.7, 3.5, 5.8, 5.1)
    arrow(2.7, 1.85, 5.8, 2.05)
    ax.annotate("", xy=(6.8, 2.72), xytext=(6.8, 3.63), arrowprops=dict(arrowstyle="-|>", color=S[0], lw=1.1, ls=(0, (2, 2))))
    ax.text(6.88, 3.1, "gather tile\nat unit x,y", fontsize=7.2, color=S[0], va="center")

    # transformer
    box(8.45, 1.15, 1.75, 4.7, "", fc=S[0])
    ax.text(9.325, 4.2, "Transformer\nencoder", ha="center", va="center", fontsize=11, fontweight="bold", color="white", linespacing=1.3)
    ax.text(9.325, 2.75, "6 layers\nd = 256, 8 heads\npadding mask for\nabsent hands\n+ LayerNorm", ha="center",
            va="center", fontsize=8.4, color="white", linespacing=1.35)
    arrow(8.0, 3.5, 8.45, 3.5)

    # heads
    ax.text(10.65, 6.1, "HEADS", fontsize=9, fontweight="bold", color=MUTED)
    box(10.6, 3.75, 2.3, 2.1, "Market head", "global + mean(tiles),\nmax(tiles), global vec\n-> MLP 256-256\n-> 21 keys x 18 count\nbuckets", fc=ORANGEL)
    box(10.6, 1.15, 2.3, 2.2, "Unit head (per unit)", "worker-token output,\npooled, global vec,\nid emb, inventory\n-> MLP 256-256\n-> 47 action logits", fc=GREENL)
    arrow(10.2, 4.8, 10.6, 4.8)
    arrow(10.2, 2.25, 10.6, 2.25)

    # decoder strip
    ax.add_patch(FancyBboxPatch((0.1, 0.1), 12.8, 0.75, boxstyle="round,pad=0.02,rounding_size=0.1", fc=LIGHT, ec="none"))
    ax.text(0.3, 0.475, "Decoder (src/agent.py)", fontsize=10, fontweight="bold", color=INK, va="center")
    ax.text(2.75, 0.475, "legal-op mask  ·  PLANT capped at seeds  ·  market key fires if P(count>0) > calibrated tau\n"
            "SELL <= shed + goods delivered this turn  ·  last-day dump  ·  R4 tomato top-up",
            fontsize=8.6, color=INK2, va="center", linespacing=1.5)
    arrow(11.75, 1.15, 11.75, 0.87)
    save(fig, "09_model_architecture.png")


if __name__ == "__main__":
    model_arch()
    pipeline(); curves(); train_time(); arch(); chain(); ladder(); tomato(); fixes()
