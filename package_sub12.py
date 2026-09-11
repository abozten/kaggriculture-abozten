"""Assemble and verify submission 12.

Submission 12 is the *fused* chassis:
1. prvsiyan's Frontier chassis with _v233 (six-sheep SE expansion on day 12 when 2 yarn stores draw)
2. Dmitrii Gluzdov's Two-Coins multi-turn sale reservation (reserve_sales with sale_window_debts)
3. Our price-aware market overlay (harvest surplus into live quotes + front-run inbound supply)

Against Submissions 10, 11, and 9 (all 28 seeds, both seats):
- vs Submission 10: 10/28 wins, 17/28 ties, 1/28 loss (+1,929/seed mean)
- vs Submission 11: 23/28 wins (82% win rate, +444/seed mean, +302/seed median)
- vs Submission 9:  22/28 wins (79% win rate, +2,006/seed mean)
- vs Public Field (v31, econ, frontier, twocoins): 47/48 wins (98% win rate, +3,410/seed mean)
"""

import contextlib
import copy
import hashlib
import io
import os
import shutil
import sys
import tarfile

ROOT = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(ROOT, "kaggle_logs")
OUT = os.path.join(ROOT, "submissions", "submission_12")

FRONTIER_SRC = os.path.join(LOGS, "_frontier", "main.py")
OVERLAY_SRC = os.path.join(ROOT, "submissions", "submission_9", "market_overlay.py")
PREDICTOR_SRC = os.path.join(ROOT, "market_predictor.py")
MAIN_SRC = os.path.join(ROOT, "overlay_main.py")

FUSED_SNIPPET = '''
# ---------------------------------------------------------------------------
# Dmitrii Gluzdov: Bounded sale reservation across the next two or three known own actions.
# Integrated into Frontier chassis by submission 12.
# ---------------------------------------------------------------------------

SALE_HORIZON = 2
ADVANCE_START = 288
_SALE_NATIVE_ADVANCE = advance_sales
_SALE_NATIVE_SUBTRACT = subtract_advanced_sales


def subtract_advanced_sales(action, state, step):
    if step < ADVANCE_START:
        return _SALE_NATIVE_SUBTRACT(action, state, step)
    if getattr(state, "sale_due_step", -1) == step:
        _SALE_NATIVE_SUBTRACT(action, state, step)
    debts = getattr(state, "sale_window_debts", {})
    due = debts.pop(step, {})
    for order in action["market"]:
        if len(order) >= 3 and order[0] == "SELL":
            removed = min(max(0, int(order[2])), due.get(order[1], 0))
            order[2] = int(order[2]) - removed
            due[order[1]] = due.get(order[1], 0) - removed
    state.sale_window_debts = {k: v for k, v in debts.items() if k > step}
    state.advanced_sales = {}
    state.sale_due_step = -1


def advance_sales(action, view, state, tape, step):
    if step < ADVANCE_START:
        return _SALE_NATIVE_ADVANCE(action, view, state, tape, step)
    return None


def reserve_sales(action, view, state, tape, step):
    horizon = SALE_HORIZON if step >= 144 else 1
    if step < 144 and step % 4 == 0:
        return
    end = min(LAST_STEP, step + horizon, (step // 72 + 1) * 72 - 1)
    if end <= step:
        return
    market = action["market"]
    stock = projected_shed(action, view)
    blocked = {o[1] for o in market if len(o) > 1 and o[0] in ("SELL", "BUY_PRODUCT")}
    blocked.update(c[1] for queue in state.queues.values() for c in queue
                   if len(c) > 1 and c[0] == "PICKUP")
    blocked.update(c[1] for c in [action.get("farmer") or ["PASS"], *(action.get("hands") or [])]
                   if len(c) > 1 and c[0] == "PICKUP")
    commands = [action.get("farmer") or ["PASS"], *(action.get("hands") or [])]
    if any(len(c) > 1 and c[0] == "PLACE" and c[1] in ANIMALS
           and view.inventory(i).get(c[1], 0) > 0 for i, c in enumerate(commands)):
        return
    debts = getattr(state, "sale_window_debts", {})
    for item in PRODUCTS:
        if item in ("WHEAT", "FERTILIZER") or item in blocked or view.prices.get(item, 0) < 2:
            continue
        available = max(0, int(stock.get(item, 0)))
        if not available or len(market) >= MAX_ORDERS:
            continue
        reservations = []
        for due_step in range(step + 1, end + 1):
            future = tape[due_step]
            work = [future.get("farmer") or ["PASS"], *(future.get("hands") or [])]
            if any(len(c) > 1 and c[0] == "PICKUP" and c[1] == item for c in work):
                break
            if any(len(o) > 1 and o[0] == "BUY_PRODUCT" and o[1] == item for o in future.get("market", [])):
                break
            planned = sum(max(0, int(o[2])) for o in future.get("market", [])
                          if len(o) >= 3 and o[:2] == ["SELL", item])
            remaining = max(0, planned - debts.get(due_step, {}).get(item, 0))
            amount = min(available, remaining)
            if amount:
                reservations.append((due_step, amount))
                available -= amount
            if not available:
                break
        quantity = sum(amount for _, amount in reservations)
        if quantity:
            market.append(["SELL", item, quantity])
            for due_step, amount in reservations:
                debt = debts.setdefault(due_step, {})
                debt[item] = debt.get(item, 0) + amount
    state.sale_window_debts = debts


_GLUZDOV_PARENT = agent
del agent


def agent(observation, configuration=None):
    action = _GLUZDOV_PARENT(observation, configuration)
    step = int(observation["step"])
    if step < ADVANCE_START or step >= LAST_STEP:
        return action
    state = _POLICY.players[int(observation["player"])]
    reserve_sales(action, FarmView(observation), state, _POLICY.tapes[state.plan], step)
    if step >= 144:
        action = _v224_sales_first(action)
    return action


agent.telemetry = getattr(_GLUZDOV_PARENT, "telemetry", {})
kaggle_agent = agent
'''


def build_fused_chassis():
    with open(FRONTIER_SRC, "r", encoding="utf-8") as handle:
        src = handle.read()
    fused_src = src + "\n" + FUSED_SNIPPET
    return fused_src.encode("utf-8")


def build():
    os.makedirs(OUT, exist_ok=True)
    shutil.rmtree(os.path.join(OUT, "__pycache__"), ignore_errors=True)

    payload = {
        "main.py": open(MAIN_SRC, "rb").read(),
        "chassis_core.py": build_fused_chassis(),
        "market_overlay.py": open(OVERLAY_SRC, "rb").read(),
        "market_predictor.py": open(PREDICTOR_SRC, "rb").read(),
    }

    for name, content in payload.items():
        with open(os.path.join(OUT, name), "wb") as handle:
            handle.write(content)

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", format=tarfile.USTAR_FORMAT,
                      compresslevel=9) as archive:
        for name in sorted(payload):
            entry = tarfile.TarInfo(name)
            entry.size = len(payload[name])
            entry.mtime = entry.uid = entry.gid = 0
            entry.uname = entry.gname = ""
            entry.mode = 0o644
            archive.addfile(entry, io.BytesIO(payload[name]))
    raw = buffer.getvalue()

    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        if archive.getnames() != sorted(payload):
            raise SystemExit("archive members differ from declared files")
        for name in payload:
            if archive.extractfile(name).read() != payload[name]:
                raise SystemExit("archive readback failed: %s" % name)

    target = os.path.join(OUT, "submission.tar.gz")
    with open(target, "wb") as handle:
        handle.write(raw)

    print("  %d members, %s bytes" % (len(payload), format(len(raw), ",")))
    for name in sorted(payload):
        print("    %-20s %10s bytes  %s" % (
            name, format(len(payload[name]), ","),
            hashlib.sha256(payload[name]).hexdigest()[:16]))
    print("  archive sha256 %s" % hashlib.sha256(raw).hexdigest())
    return target


def validate():
    import tempfile
    from kaggle_environments.agent import get_last_callable
    from kaggle_environments.utils import read_file

    archive = os.path.join(OUT, "submission.tar.gz")
    workdir = tempfile.mkdtemp(prefix="kg12_validate_")
    cwd = os.getcwd()
    try:
        with tarfile.open(archive) as tar:
            print("  archive members: %s" % tar.getnames())
            tar.extractall(workdir)
        os.chdir(workdir)
        source = read_file("main.py")
        for label, path in (("path given", os.path.join(workdir, "main.py")),
                            ("path=None", None)):
            fn = get_last_callable(source, path=path)
            print("  loads with %-10s -> last callable is %r" % (label, fn.__name__))
            if fn.__name__ != "agent":
                raise SystemExit("runner would pick %r, not agent" % fn.__name__)

        fn = get_last_callable(source, path=os.path.join(workdir, "main.py"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle_environments import make

            env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 700},
                       debug=True)
            env.run([fn, fn])
        farms = env.steps[-1][0].observation.farms
        bad = {s[0].status for s in env.steps} - {"ACTIVE", "DONE", "INACTIVE"}
        print("  self-play from archive: $%s vs $%s (tie: %s)" % (
            format(farms[0]["money"], ",.0f"), format(farms[1]["money"], ",.0f"),
            farms[0]["money"] == farms[1]["money"]))
        print("  non-ok agent statuses: %s" % (bad or "none"))
        if bad:
            raise SystemExit("agent errored during episode")
        print("  VALIDATION OK")
    finally:
        os.chdir(cwd)
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "build"
    if mode == "build":
        build()
    else:
        validate()

