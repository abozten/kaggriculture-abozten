"""Live, reacting head-to-heads against the V37 lineage (Ahmed Berat Ozer).

    python eval_v37.py duel CAND REF [n_seeds] [seed_offset]
names: v37, ahmed_new, submission_N, or any path to a main.py
"""
import os, sys, statistics
from math import comb
import eval_sub8 as E

ROOT = E.ROOT
EXTRA = {"v37": "kaggle_logs/_v37/main.py", "ahmed_new": "kaggle_logs/_ahmed_new/main.py", "v37x": "kaggle_logs/_v37x/main.py", "twocoins": "kaggle_logs/_twocoins/main.py", "frontier": "kaggle_logs/_frontier/main.py", "econ": "kaggle_logs/_econ/main.py"}
_base = E._resolve
for _n in ("h5","h6","h8","h6w","h10","w6","w8","w12","w10","w16","w24","w48","react","w20","w26","w30","react2","rlpol150","rlpol","rlx","rlxw","v38","v38pol","v38tpl"):
    EXTRA[_n] = "kaggle_logs/_%s/main.py" % _n


def _resolve(name):
    if name in EXTRA:
        return os.path.join(ROOT, EXTRA[name])
    if name.endswith(".py"):
        return os.path.abspath(name)
    return _base(name)


E._resolve = _resolve


def main():
    cand, ref = sys.argv[2], sys.argv[3]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 12
    off = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    seeds = E.SEEDS[off:off + n]
    rows = E.duel(cand, ref, seeds)
    deltas = []
    for seed in sorted(rows):
        c, r = rows[seed]
        deltas.append(c - r)
        print("  seed %5d %s  %s $%10s  %s $%10s  d $%+10s" % (
            seed, "WIN " if c > r else "loss", cand, format(c, ",.0f"), ref, format(r, ",.0f"), format(c - r, ",.0f")))
    w, k = sum(d > 0 for d in deltas), len(deltas)
    p = sum(comb(k, i) for i in range(w, k + 1)) / 2 ** k
    print("%s vs %s: %d/%d  mean $%s  median $%s  p=%.4f" % (
        cand, ref, w, k, format(statistics.mean(deltas), "+,.0f"), format(statistics.median(deltas), "+,.0f"), p))


def field():
    """KG_ARM env var(s) apply to v37x only. Compare v37x and v37 vs the same field.

    python eval_v37.py field [n_seeds] [opponents,comma]
    """
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    opps = (sys.argv[3] if len(sys.argv) > 3 else "submission_16,twocoins,frontier,econ").split(",")
    seeds = E.SEEDS[:n]
    tot = {"v37x": [], "v37": []}
    flips_up = flips_down = 0
    for o in opps:
        rx = E.duel("v37x", o, seeds)
        r0 = E.duel("v37", o, seeds)
        dx = [rx[s][0] - rx[s][1] for s in seeds]
        d0 = [r0[s][0] - r0[s][1] for s in seeds]
        up = sum(a > 0 >= b for a, b in zip(dx, d0)); dn = sum(b > 0 >= a for a, b in zip(dx, d0))
        flips_up += up; flips_down += dn
        tot["v37x"] += dx; tot["v37"] += d0
        print("  vs %-14s v37x %2d/%d $%9s | v37 %2d/%d $%9s | paired $%+8s  flips +%d -%d" % (
            o, sum(d > 0 for d in dx), n, format(statistics.mean(dx), "+,.0f"),
            sum(d > 0 for d in d0), n, format(statistics.mean(d0), "+,.0f"),
            format(statistics.mean(a - b for a, b in zip(dx, d0)), ",.0f"), up, dn))
    print("FIELD paired mean $%s  flips +%d -%d" % (
        format(statistics.mean(a - b for a, b in zip(tot["v37x"], tot["v37"])), "+,.0f"), flips_up, flips_down))


if __name__ == "__main__":
    {"duel": main, "field": field}[sys.argv[1]]()
