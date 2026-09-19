"""Re-read every sweep on the statistic the competition actually scores.

Kaggle's simulation leaderboard updates a rating from the *outcome* of each
episode, not from the size of the purse. A lever that wins $20k more in games it
already won and loses three games by $200 is a loss on the leaderboard and a
gain on the mean. So the test is McNemar's on flipped outcomes: cells this arm
wins that the base loses, against cells the base wins and this arm loses.
"""
import glob, json, os, statistics, sys
from math import comb

LOGS = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture\kaggle_logs"
RATINGS = {}
for p in sorted(glob.glob(os.path.join(LOGS, "_tape_*"))):
    m = json.load(open(os.path.join(p, "meta.json")))
    if m.get("opp_rating"):
        RATINGS[os.path.basename(p)] = m["opp_rating"]


def elo(pairs):
    if not pairs or all(s == 1 for _, s in pairs) or all(s == 0 for _, s in pairs):
        return None
    lo, hi = 0.0, 5000.0
    for _ in range(200):
        mid = (lo + hi) / 2
        exp = sum(1.0 / (1 + 10 ** ((r - mid) / 400.0)) for r, _ in pairs)
        lo, hi = (mid, hi) if exp < sum(s for _, s in pairs) else (lo, mid)
    return (lo + hi) / 2


def mcnemar(a_wins_b_loses, b_wins_a_loses):
    n = a_wins_b_loses + b_wins_a_loses
    if n == 0:
        return 1.0
    k = a_wins_b_loses
    return sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n


def report(path, base_key=None):
    acc = json.load(open(path))
    keys = list(acc)
    base_key = base_key or ("base" if "base" in keys else keys[0])
    base = acc[base_key]
    print("\n=== %s (base = %s) ===" % (os.path.basename(path), base_key))
    print("%-10s %7s %7s %8s | %6s %6s %8s | %12s"
          % ("arm", "wins", "win%", "mean $", "flip+", "flip-", "McNemar", "implied Elo"))
    for k in keys:
        v = acc[k]
        common = [s for s in v if s in base]
        wins = sum(1 for s in common if v[s] > 0)
        up = sum(1 for s in common if v[s] > 0 >= base[s])
        dn = sum(1 for s in common if base[s] > 0 >= v[s])
        pairs = [(RATINGS[s], 1.0 if v[s] > 0 else (0.5 if v[s] == 0 else 0.0))
                 for s in common if s in RATINGS]
        e = elo(pairs)
        print("%-10s %7d %6.0f%% %8.0f | %6d %6d %8.4f | %12s"
              % (k, wins, 100.0 * wins / len(common),
                 statistics.mean([v[s] for s in common]), up, dn, mcnemar(up, dn),
                 "%.0f" % e if e else "n/a"))


for arg in sys.argv[1:]:
    if os.path.exists(arg):
        report(arg)
