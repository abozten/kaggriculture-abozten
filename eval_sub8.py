"""Reproduce the Submission 8 numbers quoted in submissions/submission_8/README.md.

Submission 8 is the public market-smart-farming runtime plus a price-aware market
overlay, so the comparison that matters is against that unmodified base agent.
The base is reconstructed from the notebook's embedded archive on first run.

    python eval_sub8.py            # 28-seed paired comparison vs the base agent
    python eval_sub8.py harden     # calibration and fail-safe checks
    python eval_sub8.py field      # vs starter and submission_7

Games run one per process, so a full sweep is minutes rather than an hour.
"""

import base64
import contextlib
import importlib.util
import io
import json
import os
import statistics
import sys
import tarfile
from concurrent.futures import ProcessPoolExecutor
from math import comb

ROOT = os.path.dirname(os.path.abspath(__file__))
NOTEBOOK = os.path.join(ROOT, "market-smart-farming-kaggriculture.ipynb")
BASE_DIR = os.path.join(ROOT, "kaggle_logs", "_base_agent")
BASE_SHA = "1b50d639c7cf4b0a32aee59d8f6468cdd9707d8dd5fb33acd4c5c276e3c750b3"

SEEDS = [700, 800, 900, 1000, 1010, 1020, 1030, 1040, 1111, 2222, 3333, 4444,
         5000, 5100, 5200, 5300, 5400, 5500, 5600, 5700, 5800, 5900,
         6000, 6100, 6200, 6300, 6400, 6500]
FIELD_SEEDS = [100, 200, 300, 400, 500, 600]


def ensure_base():
    """Extract the unmodified notebook agent, so we compare against the real base."""
    marker = os.path.join(BASE_DIR, "main.py")
    if os.path.exists(marker):
        return BASE_DIR
    import hashlib

    with io.open(NOTEBOOK, encoding="utf-8") as stream:
        notebook = json.load(stream)
    payload = None
    for cell in notebook["cells"]:
        source = "".join(cell["source"])
        if "ARCHIVE_B64" in source:
            payload = source.split('ARCHIVE_B64 = """')[1].split('"""')[0]
            break
    if payload is None:
        raise SystemExit("no ARCHIVE_B64 cell found in the notebook")
    data = base64.b64decode(payload)
    if hashlib.sha256(data).hexdigest() != BASE_SHA:
        raise SystemExit("notebook archive does not match the expected checksum")
    os.makedirs(BASE_DIR, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(BASE_DIR)
    return BASE_DIR


def _resolve(name):
    if name in ("starter", "random", "pass"):
        return name
    if name == "base":
        return os.path.join(BASE_DIR, "main.py")
    return os.path.join(ROOT, "submissions", name, "main.py")


def _load(name, alias):
    """Load under a private module name so each game gets fresh globals."""
    path = _resolve(name)
    if not os.path.isabs(path):
        return path
    spec = importlib.util.spec_from_file_location(alias, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.agent


def _play(job):
    a, b, seed = job
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make

        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run([_load(a, "A_" + a), _load(b, "B_" + b)])
        farms = env.steps[-1][0].observation.farms
    return a, b, seed, farms[0]["money"], farms[1]["money"]


def duel(cand, ref, seeds):
    """Play cand in both seats against ref; average the two seats per seed.

    The engine quotes both farms off the same pre-commit supply, so the seats
    usually produce identical episodes -- but not always (they diverge on
    roughly one seed in thirty, occasionally enough to flip the winner), so
    average rather than trusting either seat alone.
    """
    jobs = [(cand, ref, s) for s in seeds] + [(ref, cand, s) for s in seeds]
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 4) - 2)) as pool:
        rows = list(pool.map(_play, jobs))
    seats = {}
    for a, _b, seed, p0, p1 in rows:
        ours, theirs = (p0, p1) if a == cand else (p1, p0)
        seats.setdefault(seed, []).append((ours, theirs))
    return {seed: (sum(o for o, _ in pair) / len(pair),
                   sum(t for _, t in pair) / len(pair))
            for seed, pair in seats.items()}


def compare():
    paired = duel("submission_8", "base", SEEDS)
    deltas = [c - r for c, r in paired.values()]
    wins, n = sum(1 for d in deltas if d > 0), len(deltas)
    p = sum(comb(n, k) for k in range(wins, n + 1)) / 2 ** n
    print("=" * 72)
    print(f"submission_8 vs the unmodified base agent, {n} seeds, both seats")
    print("=" * 72)
    for seed in sorted(paired):
        c, r = paired[seed]
        print(f"  seed {seed:>5}  {'WIN ' if c > r else 'loss'}  "
              f"sub8 ${c:>10,.0f}   base ${r:>10,.0f}   delta ${c - r:>+9,.0f}")
    print("-" * 72)
    print(f"  seeds won        : {wins}/{n}  ({wins / n * 100:.0f}%)")
    print(f"  paired mean delta: ${statistics.mean(deltas):+,.0f}")
    print(f"  paired median    : ${statistics.median(deltas):+,.0f}")
    print(f"  best / worst     : ${max(deltas):+,.0f} / ${min(deltas):+,.0f}")
    print(f"  one-sided binomial p = {p:.4f}")


def field():
    for opponent, seeds in (("starter", SEEDS[:10]), ("submission_7", FIELD_SEEDS)):
        for who in ("submission_8", "base"):
            paired = duel(who, opponent, seeds)
            ours = [c for c, _ in paired.values()]
            print(f"{who:<14} vs {opponent:<14} median ${statistics.median(ours):>10,.0f}   "
                  f"mean ${statistics.mean(ours):>10,.0f}")


def harden():
    """The overlay must never be able to break the agent."""
    def load(name, alias):
        spec = importlib.util.spec_from_file_location(alias, _resolve(name))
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
        return env

    cand, ref = load("submission_8", "h1"), load("base", "h2")
    env = play([cand.agent, ref.agent], {"marketParams": {"WOOL": {"base": 400}}})
    money = env.steps[-1][0].observation.farms
    reasons = [p.brain.disabled_reason for p in cand._candidate.adapter.parent.players.values()]
    print(f"1. marketParams override -> sub8 ${money[0]['money']:,.0f}  base ${money[1]['money']:,.0f}")
    print(f"   overlay stood down: {reasons}")

    cand2, ref2 = load("submission_8", "h3"), load("base", "h4")
    overlay = sys.modules[next(k for k in sys.modules if k.startswith("_kg_market_overlay"))]
    original = overlay.MarketBrain.harvest

    def boom(self, *args, **kwargs):
        raise RuntimeError("injected overlay failure")

    overlay.MarketBrain.harvest = boom
    broken = play([cand2.agent, ref2.agent])
    overlay.MarketBrain.harvest = original
    baseline = play([load("base", "h5").agent, load("base", "h6").agent])
    got = broken.steps[-1][0].observation.farms[0]["money"]
    want = baseline.steps[-1][0].observation.farms[0]["money"]
    print(f"2. overlay raises        -> sub8 ${got:,.0f}  (untouched route ${want:,.0f})")
    print(f"   degrades to the stored route exactly: {got == want}")


if __name__ == "__main__":
    ensure_base()
    mode = sys.argv[1] if len(sys.argv) > 1 else "compare"
    {"compare": compare, "field": field, "harden": harden}[mode]()
