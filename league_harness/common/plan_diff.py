"""Where does a rival's physical plan leave ours? Farm composition and money, both seats, by day.

    python plan_diff.py replay.json [days=10,12,...]
"""
import collections, json, sys

OURS = "abozten"
ITEMS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "GOOSE", "COW", "SHEEP", "COOP", "PASTURE", "WEED"]


def farm_row(f):
    c = collections.Counter()
    for row in f["tiles"]:
        for t in row:
            if isinstance(t, dict):
                c[t.get("crop") or t.get("animal") or t["kind"]] += 1
    return c


def main():
    rep = json.load(open(sys.argv[1], encoding="utf-8")); st = rep["steps"]
    us = rep["info"]["TeamNames"].index(OURS); th = 1 - us
    days = [int(d) for d in sys.argv[2].split(",")] if len(sys.argv) > 2 else list(range(8, 30, 2))
    first = next((t for t in range(1, len(st)) if st[t][us].get("action") != st[t][th].get("action")), None)
    print("rival %s | first differing action at step %s" % (rep["info"]["TeamNames"][th], first))
    print("%4s %6s | %-40s | %-40s" % ("day", "gap", "US  q hands " + " ".join(i[:2] for i in ITEMS), "THEM"))
    for d in days:
        t = min(24 * d + 12, len(st) - 1); ff = st[t][0]["observation"]["farms"]
        cells = []
        for s in (us, th):
            c = farm_row(ff[s])
            cells.append("%d %2d  " % (len(ff[s]["unlocked_quadrants"]), len(ff[s]["hands"])) + " ".join("%2d" % c[i] for i in ITEMS))
        print("%4d %+6d | %-40s | %-40s" % (d, ff[us]["money"] - ff[th]["money"], cells[0], cells[1]))
    # purchases by day block
    for s, n in ((us, "US"), (th, "THEM")):
        b = collections.defaultdict(collections.Counter)
        for t in range(1, len(st)):
            for o in (st[t][s].get("action") or {}).get("market") or []:
                if isinstance(o, list) and o and o[0] not in ("SELL",):
                    q = int(o[2]) if len(o) > 2 and str(o[2]).lstrip("-").isdigit() else 1
                    b[(t - 1) // 72]["%s:%s" % (o[0].replace("BUY_", "")[:4], (o[1] if len(o) > 1 else "")[:4])] += q
        print(n, " | ".join("d%d-%d %s" % (k * 3, k * 3 + 2, dict(v)) for k, v in sorted(b.items()) if k >= 3))


if __name__ == "__main__":
    main()
