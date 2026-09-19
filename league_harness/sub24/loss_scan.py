"""Why did a submission lose? One line per downloaded replay in a directory.

    python loss_scan.py dl_sub24 [team_substring]
"""
import collections, glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "common"))
from monitor import routes, opening  # noqa: E402


OURS = "Berat"      # our team name contains this unless overridden


def route_of(st, s, R):
    best = None
    for rid, tape in R.items():
        hit = sum(1 for t in range(150, min(640, len(st) - 1), 3)
                  if (st[t + 1][s].get("action") or {}).get("farmer") == tape[t].get("farmer"))
        if best is None or hit > best[1]: best = (rid, hit)
    return best


def main():
    d = sys.argv[1]; key = sys.argv[2] if len(sys.argv) > 2 else None
    R = routes()
    for p in sorted(glob.glob(os.path.join(d, "*.json"))):
        rep = json.load(open(p, encoding="utf-8"))
        st = rep["steps"]; teams = rep["info"]["TeamNames"]
        us = next((i for i, t in enumerate(teams) if key and key in t), None)
        if us is None:
            us = 0 if len(sys.argv) <= 2 else 0
        th = 1 - us
        last = st[-1]
        f = last[0]["observation"]["farms"]
        status = [last[i].get("status") for i in (0, 1)]
        h30 = [len(st[min(30, len(st) - 1)][0]["observation"]["farms"][i]["hands"]) for i in (0, 1)]
        shops = (st[min(145, len(st) - 1)][0]["observation"].get("town") or {}).get("unlocked_shops") or []
        ru, rt = route_of(st, us, R), route_of(st, th, R)
        gap = {}
        for day in (2, 5, 10, 15, 20, 25):
            t = min(24 * day + 6, len(st) - 1); ff = st[t][0]["observation"]["farms"]
            gap[day] = round(ff[us]["money"] - ff[th]["money"])
        print("ep %s %-22s steps %d status %s hands30 %s/%s open us[%s] them[%s] shops %s route us %s them %s | gap %s | final %+d" % (
            rep["info"]["EpisodeId"], teams[th].encode("ascii", "replace").decode()[:22], len(st), status, h30[us], h30[th],
            opening(st, us), opening(st, th), "+".join(s[:4] for s in shops[:2]), ru, rt, gap,
            f[us]["money"] - f[th]["money"]))


if __name__ == "__main__":
    main()
