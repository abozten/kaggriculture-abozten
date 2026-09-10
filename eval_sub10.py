"""Bench the three newly-added public notebooks against submission 9 and its chassis.

Submission 9 is the ahmetberat v31 chassis plus our market overlay. The three new
notebooks (`frontier`, `econ`, `twocoins`) come from the same yhay81 shop-router
lineage, so the question is whether any of them is a stronger chassis to port the
overlay onto.

    python eval_sub10.py smoke              # one game each, does it load and run
    python eval_sub10.py rr [n_seeds]       # round robin over the field
    python eval_sub10.py duel A B [n_seeds] # paired head-to-head
"""

import os
import statistics
import sys
from math import comb

import eval_sub8 as E
import eval_sub9 as E9

ROOT = E.ROOT
LOGS = os.path.join(ROOT, "kaggle_logs")
PUBLIC = {"frontier": "_frontier", "econ": "_econ", "twocoins": "_twocoins"}
# Candidates built by build_candidate.py: a public chassis plus our overlay.
PUBLIC.update({"c_" + k: "_cand_" + k
               for k in ("v31", "frontier", "econ", "twocoins")})

SEEDS = E.SEEDS

# Every sweep in this repo tunes on the first 12 seeds. Set KG_SEED_OFFSET to
# start further in and score on seeds no tuning decision has ever seen.
_OFFSET = int(os.environ.get("KG_SEED_OFFSET", "0"))
if _OFFSET:
    SEEDS = SEEDS[_OFFSET:]

_resolve9 = E9._resolve


def _resolve(name):
    if name in PUBLIC:
        return os.path.join(LOGS, PUBLIC[name], "main.py")
    return _resolve9(name)


E._resolve = _resolve
E9._resolve = _resolve


def paired(cand, ref, seeds):
    rows = E.duel(cand, ref, seeds)
    deltas = [c - r for c, r in rows.values()]
    wins, n = sum(1 for d in deltas if d > 0), len(deltas)
    p = sum(comb(n, k) for k in range(wins, n + 1)) / 2 ** n
    return rows, deltas, wins, n, p


def _line(cand, ref, deltas, wins, n, p):
    return "  %-13s vs %-13s %2d/%2d (%3.0f%%)  mean $%9s  median $%9s  p=%.4f" % (
        cand, ref, wins, n, wins / n * 100,
        format(statistics.mean(deltas), "+,.0f"),
        format(statistics.median(deltas), "+,.0f"), p)


def smoke():
    for name in PUBLIC:
        try:
            _a, _b, seed, p0, p1 = E._play((name, "v31", 700))
            print("  %-10s seed %d -> $%s   v31 $%s   %s" % (
                name, seed, format(p0, ",.0f"), format(p1, ",.0f"),
                "WIN" if p0 > p1 else "loss"))
        except Exception as exc:
            print("  %-10s FAILED: %s: %s" % (name, type(exc).__name__, exc))


def rr(n=12):
    seeds = SEEDS[:n]
    field = ["submission_9", "v31", "frontier", "econ", "twocoins"]
    print("Round robin, %d seeds, both seats" % len(seeds))
    print("=" * 78)
    for i, cand in enumerate(field):
        for ref in field[i + 1:]:
            _rows, deltas, wins, ns, p = paired(cand, ref, seeds)
            print(_line(cand, ref, deltas, wins, ns, p))


def gauntlet(n=12):
    """Score each contender against the same field of public opponents.

    The head-to-head between two overlay agents understates the difference
    between them: both front-run, so they crash the same market on each other
    and the margin collapses. The leaderboard is not that match -- it is a draw
    against a field that is mostly these public notebooks -- so rank contenders
    by how they do against that field, not against each other.
    """
    seeds = SEEDS[:n]
    contenders = sys.argv[2].split(",") if len(sys.argv) > 2 else ["submission_9", "c_twocoins"]
    opponents = ["v31", "econ", "frontier", "twocoins"]
    print("Gauntlet: %d seeds, both seats, vs %s" % (len(seeds), ", ".join(opponents)))
    print("=" * 88)
    for cand in contenders:
        wins = total = 0
        margins = []
        cash = []
        for ref in opponents:
            rows, deltas, w, ns, _p = paired(cand, ref, seeds)
            wins += w
            total += ns
            margins.extend(deltas)
            cash.extend(c for c, _ in rows.values())
            print("  %-13s vs %-10s %2d/%2d  margin $%9s" % (
                cand, ref, w, ns, format(statistics.mean(deltas), "+,.0f")))
        print("  %-13s OVERALL    %2d/%2d (%3.0f%%)  mean margin $%9s  mean cash $%9s" % (
            cand, wins, total, wins / total * 100,
            format(statistics.mean(margins), "+,.0f"),
            format(statistics.mean(cash), ",.0f")))
        print("-" * 88)


def harden():
    """The overlay must never be able to break the chassis it sits on."""
    import contextlib
    import importlib.util
    import io

    def load(path, alias):
        spec = importlib.util.spec_from_file_location(alias, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
        return module

    def play(agents, config=None, seed=200):
        settings = {"episodeSteps": 720, "seed": seed}
        settings.update(config or {})
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle_environments import make

            env = make("kaggriculture", configuration=settings, debug=False)
            env.run(agents)
        return env.steps[-1][0].observation.farms

    cand = os.path.join(ROOT, "submissions", "submission_10", "main.py")
    ref = _resolve("twocoins")

    # 1. A tuned marketParams means our pricing model may not be the engine's.
    #    The overlay must notice and stand down for the rest of the episode.
    a = load(cand, "h1")
    money = play([a.agent, load(ref, "h2").agent], {"marketParams": {"WOOL": {"base": 400}}})
    state = [(b.calibrated, b.disabled_reason, b.harvested_units)
             for _, b, _ in a._BRAINS.values()]
    print("1. marketParams override -> sub10 $%s  twocoins $%s" % (
        format(money[0]["money"], ",.0f"), format(money[1]["money"], ",.0f")))
    print("   overlay stood down: %s" % state)

    # 2. If the overlay raises, the agent must be exactly the bare chassis.
    b = load(cand, "h3")
    original = b.market_overlay.MarketBrain.harvest

    def boom(self, *args, **kwargs):
        raise RuntimeError("injected overlay failure")

    b.market_overlay.MarketBrain.harvest = boom
    got = play([b.agent, load(ref, "h4").agent])[0]["money"]
    b.market_overlay.MarketBrain.harvest = original
    want = play([load(ref, "h5").agent, load(ref, "h6").agent])[0]["money"]
    print("2. overlay raises        -> sub10 $%s  (untouched chassis $%s)" % (
        format(got, ",.0f"), format(want, ",.0f")))
    print("   degrades to the chassis route exactly: %s" % (got == want))


def duel():
    cand, ref = sys.argv[2], sys.argv[3]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else len(SEEDS)
    rows, deltas, wins, ns, p = paired(cand, ref, SEEDS[:n])
    print("=" * 78)
    print("%s vs %s, %d seeds, both seats" % (cand, ref, ns))
    print("=" * 78)
    for seed in sorted(rows):
        c, r = rows[seed]
        print("  seed %5d  %s  %s $%10s   %s $%10s   delta $%+9s" % (
            seed, "WIN " if c > r else "loss", cand, format(c, ",.0f"),
            ref, format(r, ",.0f"), format(c - r, ",.0f")))
    print("-" * 78)
    print(_line(cand, ref, deltas, wins, ns, p))


if __name__ == "__main__":
    E9.ensure_v31()
    mode = sys.argv[1] if len(sys.argv) > 1 else "rr"
    if mode == "duel":
        duel()
    elif mode == "harden":
        harden()
    elif mode == "gauntlet":
        gauntlet(int(sys.argv[3]) if len(sys.argv) > 3 else 12)
    elif mode == "smoke":
        smoke()
    else:
        rr(int(sys.argv[2]) if len(sys.argv) > 2 else 12)
