"""Reproduce the Submission 9 numbers quoted in submissions/submission_9/README.md.

Submission 9 is Ahmed Berat Ozer's public v31 chassis plus our price-aware market
overlay, so the comparison that matters is against that unmodified chassis. The
chassis is reconstructed from `ahmetberat.ipynb` on first run and checked against
the notebook's own integrity hash.

    python eval_sub9.py            # 28-seed paired comparison vs the v31 chassis
    python eval_sub9.py harden     # calibration and fail-safe checks
    python eval_sub9.py field      # vs submission_8, MSF base and starter

Games run one per process, so a full sweep is minutes rather than an hour.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import statistics
import sys
from math import comb

import eval_sub8 as E

ROOT = E.ROOT
NOTEBOOK = os.path.join(ROOT, "ahmetberat.ipynb")
V31_DIR = os.path.join(ROOT, "kaggle_logs", "_ahmet")
V31_SHA = "3a72da1f2b3b31386366988408503f01581c285529137317c785ea4863b341ab"

SEEDS = E.SEEDS


def ensure_v31():
    """Extract the unmodified v31 chassis from the notebook's writefile cell."""
    target = os.path.join(V31_DIR, "main.py")
    if os.path.exists(target):
        return target
    with io.open(NOTEBOOK, encoding="utf-8") as stream:
        notebook = json.load(stream)
    body = None
    for cell in notebook["cells"]:
        source = "".join(cell["source"])
        if source.startswith("%%writefile main.py"):
            body = source.split("\n", 1)[1].replace("\r\n", "\n").encode()
            break
    if body is None:
        raise SystemExit("no '%%writefile main.py' cell found in ahmetberat.ipynb")
    if hashlib.sha256(body).hexdigest() != V31_SHA:
        raise SystemExit("v31 source does not match the notebook's integrity hash")
    os.makedirs(V31_DIR, exist_ok=True)
    with open(target, "wb") as handle:
        handle.write(body)
    return target


_resolve_base = E._resolve


def _resolve(name):
    if name == "v31":
        return os.path.join(V31_DIR, "main.py")
    return _resolve_base(name)


E._resolve = _resolve


def _report(title, cand, ref, seeds):
    paired = E.duel(cand, ref, seeds)
    deltas = [c - r for c, r in paired.values()]
    wins, n = sum(1 for d in deltas if d > 0), len(deltas)
    p = sum(comb(n, k) for k in range(wins, n + 1)) / 2 ** n
    if title:
        print("=" * 74)
        print(title)
        print("=" * 74)
        for seed in sorted(paired):
            c, r = paired[seed]
            print("  seed %5d  %s  sub9 $%10s   %s $%10s   delta $%+9s" % (
                seed, "WIN " if c > r else "loss", format(c, ",.0f"),
                ref, format(r, ",.0f"), format(c - r, ",.0f")))
        print("-" * 74)
    print("  %-28s %2d/%2d (%3.0f%%)  mean $%s  median $%s  p=%.4f" % (
        "%s vs %s" % (cand, ref), wins, n, wins / n * 100,
        format(statistics.mean(deltas), "+,.0f"),
        format(statistics.median(deltas), "+,.0f"), p))


def compare():
    _report("submission_9 vs the unmodified v31 chassis, 28 seeds, both seats",
            "submission_9", "v31", SEEDS)


def field():
    for ref in ("submission_8", "base", "starter"):
        _report(None, "submission_9", ref, SEEDS[:12])


def harden():
    """The overlay must never be able to break the chassis."""
    def load(path, alias):
        spec = importlib.util.spec_from_file_location(alias, path)
        module = importlib.util.module_from_spec(spec)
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

    s9, v31 = _resolve("submission_9"), _resolve("v31")

    cand = load(s9, "h1")
    money = play([cand.agent, load(v31, "h2").agent],
                 {"marketParams": {"WOOL": {"base": 400}}})
    state = [(b.calibrated, b.disabled_reason, b.harvested_units)
             for _, b in cand._BRAINS.values()]
    print("1. marketParams override -> sub9 $%s  v31 $%s" % (
        format(money[0]["money"], ",.0f"), format(money[1]["money"], ",.0f")))
    print("   overlay stood down: %s" % state)

    cand2 = load(s9, "h3")
    overlay = cand2.market_overlay
    original = overlay.MarketBrain.harvest

    def boom(self, *args, **kwargs):
        raise RuntimeError("injected overlay failure")

    overlay.MarketBrain.harvest = boom
    got = play([cand2.agent, load(v31, "h4").agent])[0]["money"]
    overlay.MarketBrain.harvest = original
    want = play([load(v31, "h5").agent, load(v31, "h6").agent])[0]["money"]
    print("2. overlay raises        -> sub9 $%s  (untouched chassis $%s)" % (
        format(got, ",.0f"), format(want, ",.0f")))
    print("   degrades to the chassis route exactly: %s" % (got == want))


if __name__ == "__main__":
    ensure_v31()
    E.ensure_base()
    mode = sys.argv[1] if len(sys.argv) > 1 else "compare"
    {"compare": compare, "field": field, "harden": harden}[mode]()
