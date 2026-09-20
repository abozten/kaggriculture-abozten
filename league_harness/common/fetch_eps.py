"""Pull episode lists for our live submissions from Kaggle's episode service.

Only Kaggle's own API is contacted, with the OAuth token already on this machine.
The filter is `submissionId`; a teamId-only request is rejected.
"""
import json, os, sys, urllib.request, urllib.error

TOKEN = open(os.path.expanduser("~/.kaggle/access_token")).read().strip()
TEAM = 16709492
SUBS = {9: 56141140, 10: 56151231, 11: 56151238, 12: 56162606, 13: 56166205,
        14: 56169455, 16: 56181579, 18: 56181574, 22: 56194398, 23: 56204189, 24: 56208004, 25: 56212951, 26: 56237494, 27: 56341191,
        31: 56369219, 34: 56372255, 35: 56395292}


def call(payload):
    req = urllib.request.Request(
        "https://www.kaggle.com/api/i/competitions.EpisodeService/ListEpisodes",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + TOKEN, "User-Agent": "kaggle-api"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


if __name__ == "__main__":
    want = [int(a) for a in sys.argv[1:]] or [16, 18]
    for label in want:
        sub = SUBS[label]
        out = call({"submissionId": sub})
        eps = [e for e in (out.get("episodes") or []) if e.get("state") == "COMPLETED"]
        json.dump(out, open("live_sub%d.json" % label, "w"))
        rated = []
        for e in eps:
            ag = e.get("agents") or []
            if len(ag) != 2 or any(a.get("reward") is None for a in ag):
                continue
            us = [a for a in ag if a.get("teamId") == TEAM]
            them = [a for a in ag if a.get("teamId") != TEAM]
            if len(us) != 1 or len(them) != 1:
                continue
            rated.append((them[0].get("initialScore") or 0, us[0]["reward"] > them[0]["reward"]))
        won = sum(1 for _, w in rated if w)
        print("sub %-3d submission %d: %3d completed, %3d usable, won %3d lost %3d"
              % (label, sub, len(eps), len(rated), won, len(rated) - won))
        if rated:
            rs = sorted(r for r, _ in rated if r)
            print("        opponent ratings %.0f..%.0f (median %.0f)"
                  % (rs[0], rs[-1], rs[len(rs) // 2]))
