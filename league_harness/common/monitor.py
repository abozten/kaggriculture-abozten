"""Ladder monitor: what are the strong teams playing right now?

Crawls Kaggle's episode service (read-only, our own OAuth token) outward from our live
submission: our opponents' submissions, ranked by rating, and their recent episodes.
For each downloaded replay and each seat it records the traits that decided games so far:

  * the step-1/2 wheat opening, and hands after the day-2 hires (cash starvation)
  * whether the seat is V37/V38 lineage (actions match the public route tapes) and the
    first step it departs from them
  * units sold per product (feeding / production mix)

Then prints the opening mix weighted by games, and flags openings not seen before
(`league_harness/monitor_known.json`).

    python monitor.py [our_sub_label=22] [top_teams=15] [episodes_per_team=6]
"""
import collections, importlib.util, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

SP = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SP)
sys.path.insert(0, SP)
import fetch_eps as F  # noqa: E402

DL = os.path.join(SP, "dl_monitor")
KNOWN = os.path.join(SP, "monitor_known.json")
PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL"]


def routes():
    spec = importlib.util.spec_from_file_location("v38m", os.path.join(ROOT, "kaggle_logs", "_v38", "main.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m._IMPL.chassis.routes


def episodes(sub):
    out = F.call({"submissionId": sub})
    return [e for e in out.get("episodes") or [] if e.get("state") == "COMPLETED"
            and len(e.get("agents") or []) == 2 and all(a.get("reward") is not None for a in e["agents"])]


def download(eid):
    p = os.path.join(DL, "episode-%d-replay.json" % eid)
    if not os.path.exists(p):
        subprocess.call("kaggle competitions replay %d -p \"%s\" -q" % (eid, DL), shell=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    return p if os.path.exists(p) else None


def opening(st, s):
    sig = []
    for t in (1, 2):
        for o in (st[t][s].get("action") or {}).get("market") or []:
            if isinstance(o, list) and len(o) >= 3 and o[1] == "WHEAT" and o[0] in ("BUY_PRODUCT", "SELL"):
                sig.append("%s%d%s" % ("B" if o[0] == "BUY_PRODUCT" else "S", int(o[2]) if str(o[2]).lstrip("-").isdigit() else -1, "" if t == 1 else "'"))
    return " ".join(sig) or "-"


def traits(path, R):
    rep = json.load(open(path, encoding="utf-8"))
    st = rep["steps"]; teams = rep["info"]["TeamNames"]
    fm = st[-1][0]["observation"]["farms"]
    rows = []
    for s in (0, 1):
        hands = len(st[min(30, len(st) - 1)][0]["observation"]["farms"][s]["hands"])
        best, depart = None, None
        for rid, tape in R.items():
            hit = sum(1 for t in range(50, min(289, len(st) - 1), 3)
                      if (st[t + 1][s].get("action") or {}).get("farmer") == tape[t].get("farmer"))
            if best is None or hit > best[1]: best = (rid, hit)
        tape = R[best[0]]
        lineage = best[1] >= 60          # out of ~80 sampled steps
        if lineage:
            depart = next((t for t in range(2, min(648, len(st) - 1))
                           if (st[t + 1][s].get("action") or {}).get("hands") != tape[t].get("hands")), None)
        sold = collections.Counter()
        for t in range(1, len(st)):
            for o in (st[t][s].get("action") or {}).get("market") or []:
                if isinstance(o, list) and len(o) >= 3 and o[0] == "SELL" and o[1] in PRODUCTS:
                    try: sold[o[1]] += max(0, int(o[2]))
                    except (TypeError, ValueError): pass
        rows.append({"team": teams[s], "opening": opening(st, s), "hands30": hands, "lineage": lineage,
                     "depart": depart, "sold": dict(sold), "margin": fm[s]["money"] - fm[1 - s]["money"],
                     "episode": rep["info"]["EpisodeId"]})
    return rows


def main():
    label = int(sys.argv[1]) if len(sys.argv) > 1 else 22
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 15
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    os.makedirs(DL, exist_ok=True)
    ours = episodes(F.SUBS[label])
    rating = {}
    for e in ours:
        for a in e["agents"]:
            if a.get("teamId") != F.TEAM:
                rating[a["submissionId"]] = max(rating.get(a["submissionId"], 0), a.get("updatedScore") or a.get("initialScore") or 0)
    subs = sorted(rating, key=lambda k: -rating[k])[:top]
    eids = []
    for sub in subs:
        eps = sorted(episodes(sub), key=lambda e: e["createTime"], reverse=True)[:per]
        eids += [e["id"] for e in eps]
    eids = sorted(set(eids))
    with ThreadPoolExecutor(6) as ex:
        paths = [p for p in ex.map(download, eids) if p]
    R = routes()
    rows = []
    for p in paths:
        try: rows += traits(p, R)
        except Exception as exc: print("skip", os.path.basename(p), type(exc).__name__, exc)
    known = set(json.load(open(KNOWN))) if os.path.exists(KNOWN) else set()
    mix = collections.Counter(r["opening"] for r in rows)
    print("%d replays, %d seats, from %d top submissions (ratings %.0f..%.0f)" % (
        len(paths), len(rows), len(subs), min(rating[s] for s in subs), max(rating[s] for s in subs)))
    print("\nopening mix (seats)    starved   win%  new?")
    for op, n in mix.most_common():
        rs = [r for r in rows if r["opening"] == op]
        print("  %-34s %3d   %3d   %4.0f%%  %s" % (op[:34], n, sum(r["hands30"] < 3 for r in rs),
                                               100 * sum(r["margin"] > 0 for r in rs) / n, "" if op in known else "NEW"))
    lin = [r for r in rows if r["lineage"]]
    print("\nV37/V38 lineage seats: %d/%d; first hands-action departure from tape (step): %s" % (
        len(lin), len(rows), sorted(collections.Counter((r["depart"] or 0) // 24 for r in lin).items())))
    print("\nstarved seats:")
    for r in rows:
        if r["hands30"] < 3 and r["lineage"]:
            print("  ep %d %-20s opening %-30s margin %+.0f" % (r["episode"], r["team"].encode("ascii", "replace").decode()[:20], r["opening"][:30], r["margin"]))
    json.dump(rows, open(os.path.join(SP, "monitor_rows.json"), "w"), indent=1)
    json.dump(sorted(known | set(mix)), open(KNOWN, "w"), indent=1)


if __name__ == "__main__":
    main()
