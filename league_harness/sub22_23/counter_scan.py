"""What are the opponents that beat submission 22 actually doing?

For each downloaded replay: who the opponent is, whether it shares our opening
(V37 lineage), where the money gap opened, how early it sells relative to our
own route's planned SELLs (the same lead measure our detector uses), and whether
it seems to react to us (sells landing right before our sells).
"""
import importlib.util, json, os, sys, collections

SP = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(SP)
ROOT = os.path.dirname(HARNESS)

OURS = "abozten"
PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER"]

spec = importlib.util.spec_from_file_location("v37tapes", os.path.join(ROOT, "kaggle_logs", "_v37", "main.py"))
V37 = importlib.util.module_from_spec(spec); spec.loader.exec_module(V37)
ROUTES = V37._IMPL.chassis.routes


def get(o, k, d=None):
    return o.get(k, d) if isinstance(o, dict) else getattr(o, k, d)


def sells(action):
    out = collections.Counter()
    for o in (action or {}).get("market") or []:
        if isinstance(o, list) and len(o) >= 3 and o[0] == "SELL" and o[1] in PRODUCTS:
            out[o[1]] += max(0, int(o[2]))
    return out


def route_guess(steps, seat):
    """Which of V37's 13 tapes our own actions match best over steps 150-640."""
    best = None
    for rid, tape in ROUTES.items():
        hit = sum(1 for t in range(150, 640, 5)
                  if (steps[t + 1][seat].get("action") or {}).get("farmer") == tape[t].get("farmer"))
        if best is None or hit > best[1]:
            best = (rid, hit)
    return best


def scan(path, info):
    rep = json.load(open(path, encoding="utf-8"))
    steps = rep["steps"]
    teams = (rep.get("info") or {}).get("TeamNames") or ["?", "?"]
    us = 0 if teams[0] == OURS else 1
    op = 1 - us
    n = len(steps)
    # lineage: identical actions over the first 48..288 steps
    same = sum(1 for t in range(1, min(289, n))
               if steps[t][0].get("action") == steps[t][1].get("action"))
    first_diff = next((t for t in range(1, n) if steps[t][0].get("action") != steps[t][1].get("action")), n)
    money = lambda t, s: steps[t][0]["observation"]["farms"][s]["money"]
    gap = [money(t, us) - money(t, op) for t in range(0, n, 24)]
    rid, hit = route_guess(steps, us)
    tape = lambda t: ROUTES[2 if t >= 648 else rid][min(t, len(ROUTES[rid]) - 1)]
    # opponent lead against OUR tape, and our own realised lead
    lead_op, lead_us = collections.Counter(), collections.Counter()
    for t in range(288, 700):
        for who, ctr in ((op, lead_op), (us, lead_us)):
            act = steps[t + 1][who].get("action") or {}
            for item, q in sells(act).items():
                if item in ("FERTILIZER",) or q <= 0:
                    continue
                k = next((u - t for u in range(t, min(708, t + 40)) if sells(tape(u)).get(item, 0) > 0), None)
                if k is not None:
                    ctr[min(k, 40)] += q
    def summ(c):
        tot = sum(c.values()) or 1
        mx = max((k for k, v in c.items() if v >= 3), default=0)
        mean = sum(k * v for k, v in c.items()) / tot
        return "mean %.1f  p90 %d  max(v>=3) %d" % (mean, sorted(sum(([k] * v for k, v in c.items()), []))[int(0.9 * (tot - 1))] if c else 0, mx)
    # where the gap moved most (per day)
    dgap = [(d, gap[d + 1] - gap[d]) for d in range(len(gap) - 1)]
    worst_days = sorted(dgap, key=lambda x: x[1])[:3]
    # opp item mix sold
    op_sold = collections.Counter(); us_sold = collections.Counter()
    for t in range(1, n):
        op_sold.update(sells(steps[t][op].get("action")))
        us_sold.update(sells(steps[t][us].get("action")))
    print("=" * 100)
    print("ep %s  %s  margin %+.0f  opp=%s (rating %.0f)  our seat %d  route %s (match %d/98)" % (
        info["episode"], "WON" if info["won"] else "LOST", info["margin"], teams[op], info["opp_rating"], us, rid, hit))
    print("  identical actions in first 288 steps: %d  (first divergence at step %d)" % (same, first_diff))
    print("  gap by day (k$):", " ".join("%.1f" % (g / 1000) for g in gap))
    print("  worst days for us:", ", ".join("d%d %+.0f" % w for w in worst_days))
    print("  opponent sale lead vs our tape:", summ(lead_op))
    print("  our sale lead vs our tape:     ", summ(lead_us))
    print("  units sold  us:", dict(us_sold))
    print("  units sold opp:", dict(op_sold))


def main():
    sel = json.load(open(os.path.join(SP, "sub22_selected.json")))
    for info in sel:
        p = os.path.join(SP, "dl", "episode-%d-replay.json" % info["episode"])
        if os.path.exists(p):
            try:
                scan(p, info)
            except Exception as exc:
                print("ep", info["episode"], "scan failed:", type(exc).__name__, exc)


if __name__ == "__main__":
    main()
