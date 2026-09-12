"""Harvest the episodes our *live* submissions actually lost, as tape opponents.

The existing 40-cell field came from submissions 9-14 and spans ratings
2734..2906. It is a good ranker but it is a fixed sample, and at 40 cells it
cannot resolve a $65-a-game effect (measured: p=0.50). These are the boards
submission 16 and 18 are losing on right now -- including two losses of about
$10,000 each to opponents rated only ~2050, which is not a rating problem, it is
something going wrong on those boards.

Tapes are tagged `live` so the field can be split back apart: a loss-only sample
cannot rank candidates on its own (every candidate loses every cell), but it is
the right place to look for a defect, and it widens the field for paired tests.
"""
import json, os, subprocess, sys

SP = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(SP, "dl")
ROOT = r"C:\Users\abozt\OneDrive\Documents\Projects\kaggriculture"
sys.path.insert(0, SP)
from build_tape import build

TEAM = 16709492
OURS = "abozten"


def rows(label):
    out = json.load(open(os.path.join(SP, "live_sub%d.json" % label)))
    got = []
    for e in out.get("episodes") or []:
        if e.get("state") != "COMPLETED":
            continue
        ag = e.get("agents") or []
        if len(ag) != 2 or any(a.get("reward") is None for a in ag):
            continue
        us = [a for a in ag if a.get("teamId") == TEAM]
        them = [a for a in ag if a.get("teamId") != TEAM]
        if len(us) != 1 or len(them) != 1:
            continue
        u, t = us[0], them[0]
        got.append({"episode": e["id"], "our_sub": u["submissionId"],
                    "our_reward": u["reward"], "opp_reward": t["reward"],
                    "opp_rating": t.get("initialScore") or 0.0,
                    "margin": u["reward"] - t["reward"],
                    "won": u["reward"] > t["reward"], "label": label})
    return got


def main():
    want = [int(a) for a in sys.argv[1:]] or [16, 18]
    pool = []
    for label in want:
        got = rows(label)
        losses = [r for r in got if not r["won"]]
        close = sorted([r for r in got if r["won"]], key=lambda r: r["margin"])[:6]
        pool.extend(losses + close)
    seen, chosen = set(), []
    for r in pool:
        if r["episode"] in seen:
            continue
        seen.add(r["episode"]); chosen.append(r)
    print("selected %d live episodes (%d losses, %d narrow wins)"
          % (len(chosen), sum(1 for r in chosen if not r["won"]),
             sum(1 for r in chosen if r["won"])))
    if not os.path.isdir(DL):
        os.makedirs(DL)
    built, failed = 0, []
    for row in chosen:
        eid = row["episode"]
        path = os.path.join(DL, "episode-%d-replay.json" % eid)
        if not os.path.exists(path):
            rc = subprocess.call(["kaggle", "competitions", "replay", str(eid), "-p", DL, "-q"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, shell=True)
            if rc != 0 or not os.path.exists(path):
                failed.append((eid, "download rc=%s" % rc)); continue
        try:
            with open(path, encoding="utf-8") as fh:
                teams = (json.load(fh).get("info") or {}).get("TeamNames") or []
            seat = 0 if (teams and teams[1] == OURS) else 1
            if not teams or teams[seat] == OURS:
                failed.append((eid, "opponent seat unclear")); continue
            slug, meta = build(path, seat)
            mp = os.path.join(ROOT, "kaggle_logs", slug, "meta.json")
            m = json.load(open(mp))
            m.update({"opp_rating": row["opp_rating"], "our_reward": row["our_reward"],
                      "our_sub": row["our_sub"], "live": True,
                      "our_label": row["label"], "league_margin": row["margin"]})
            json.dump(m, open(mp, "w"), indent=1)
            built += 1
            print("  %-11d sub%-3d rating %7.1f seat %d margin %+9.0f  %s"
                  % (eid, row["label"], row["opp_rating"], seat, row["margin"],
                     (meta.get("team") or "?")[:22].encode("ascii", "replace").decode()))
        except Exception as exc:                       # noqa: BLE001
            failed.append((eid, repr(exc)[:140]))
        finally:
            if os.path.exists(path):
                os.remove(path)
    print("\nbuilt %d tapes; %d failed" % (built, len(failed)))
    for eid, why in failed[:12]:
        print("  %s: %s" % (eid, why.encode("ascii", "replace").decode()))


if __name__ == "__main__":
    main()
