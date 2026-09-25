"""Summarise refplan A/B files: per team and overall, our money vs the team's own, labor, key items.

    python submissions/submission_52/tools/absummary.py TAG [TAG ...]
"""
import collections, json, sys
for tag in sys.argv[1:]:
    rows = [json.loads(l) for l in open(f'submissions/submission_52/validation/ab_{tag}.jsonl', encoding='utf-8')]
    rows.sort(key=lambda r: (r['team'], r['ep']))
    by = collections.defaultdict(list)
    for r in rows:
        by[r['team'][:12]].append(r)
    allm, allr = [], []
    for team, rs in by.items():
        ok = [r for r in rs if 'money' in r['ours']]
        m = [r['ours']['money'] for r in ok]; ref = [r['ref']['money'] for r in ok]
        allm += m; allr += ref
        lab = [r['ours'].get('labor', {}) for r in ok]
        print(f"{tag:10s} {team:12s} sub52 {[round(x) for x in m]} mean {round(sum(m) / max(1, len(m)))} | ref {round(sum(ref) / max(1, len(ref)))}"
              f" | eff {[l.get('eff') for l in lab]} mpo {[l.get('mpo') for l in lab]}"
              + (f" | ERRORS {len(rs) - len(ok)}" if len(ok) < len(rs) else ''))
    if len(by) > 1:
        print(f"{tag:10s} {'ALL':12s} n {len(allm)} sub52 mean {round(sum(allm) / max(1, len(allm)))} | ref {round(sum(allr) / max(1, len(allr)))} | ratio {sum(allm) / max(1, sum(allr)):.3f}")
