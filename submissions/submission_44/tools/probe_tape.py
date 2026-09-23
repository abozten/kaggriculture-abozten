"""One-cell instrumented probe: candidate vs recorded tape, with telemetry.

Usage: python tools/probe_tape.py <agent_main.py> <replay.json>
Prints agent telemetry, final livestock census, and product sales.
"""
import collections
import contextlib
import importlib.util
import io
import json
import os
import sys

SP = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SP, "..", "..", "..", "league_harness", "common"))
from build_tape import build  # noqa: E402

ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
OURS = "abozten"


def load(path, alias):
    s = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m.agent


def main():
    agent_path, replay_path = sys.argv[1], sys.argv[2]
    forced_route = int(sys.argv[3]) if len(sys.argv) > 3 else None
    rep = json.load(open(replay_path, encoding="utf-8"))
    teams = rep["info"]["TeamNames"]
    us = teams.index(OURS)
    slug, meta = build(replay_path, 1 - us, name="_ltape_probe")
    cfg = dict(meta["configuration"] or {})
    cfg["seed"] = meta["seed"]
    cfg["episodeSteps"] = 721
    opp, mine = meta["seat"], 1 - meta["seat"]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from kaggle_environments import make
        env = make("kaggriculture", configuration=cfg, debug=True)
        pair = [None, None]
        pair[opp] = load(os.path.join(ROOT, "kaggle_logs", slug, "main.py"), "TAPE_probe")
        cand = load(agent_path, "CAND_probe")
        if forced_route is not None:
            chassis = cand.__globals__["_IMPL"].chassis
            parent_router = chassis.router

            def router(observation, step, state):
                route = parent_router(observation, step, state)
                if 144 <= step < 648 and state.get("route") is not None:
                    state["route"] = forced_route
                    return forced_route
                return route

            chassis.router = router
        pair[mine] = cand
        env.run(pair)
    last = env.steps[-1]
    fmine = last[mine]["observation"]["farms"][mine]
    fopp = last[opp]["observation"]["farms"][opp]
    print("margin (mine-opp): %+d" % (fmine["money"] - fopp["money"]))
    print("mine money %.0f opp money %.0f" % (fmine["money"], fopp["money"]))
    print("forced route:", forced_route)
    live = collections.Counter()
    for row in fmine["tiles"]:
        for t in row:
            if isinstance(t, dict) and t.get("animal"):
                live[t["animal"]] += 1
    print("mine live animals:", dict(live))
    sold = collections.Counter()
    buys = collections.Counter()
    for t in range(1, len(env.steps)):
        for o in (env.steps[t][mine].get("action") or {}).get("market") or []:
            if isinstance(o, list) and len(o) >= 3 and isinstance(o[2], int):
                if o[0] == "SELL":
                    sold[o[1]] += o[2]
                elif o[0] == "BUY_ANIMAL":
                    buys[o[1]] += o[2]
    print("mine sold:", dict(sold))
    print("mine animal buys:", dict(buys))
    tel = getattr(cand, "telemetry", {})
    for k in ("_SUB42_REPORT",):
        if k in tel:
            print(k, tel[k])
    for k, v in tel.items():
        if isinstance(v, dict) and "pump_buys" in v:
            print(k, {kk: v[kk] for kk in ("pump_buys", "pump_units", "pump_skips") if kk in v})
        if isinstance(v, dict) and "herd_species" in v:
            print(k, v)


if __name__ == "__main__":
    main()
