"""Per-episode cash gap (us - them) by market key from anatomy rows. python tools/lossdiff.py ANAT.jsonl [team]"""
import json, sys, collections
team = sys.argv[2] if len(sys.argv) > 2 else 'abozten'
rows = [json.loads(l) for l in open(sys.argv[1]) if '"error"' not in l]
by = collections.defaultdict(dict)
for r in rows:
    by[r['ep']]['us' if team.lower() in r['label'].lower() else 'them'] = r
agg = collections.Counter(); n = 0
for ep, d in by.items():
    if 'us' not in d or 'them' not in d:
        continue
    n += 1
    us, th = d['us'], d['them']
    keys = set(us['cash']) | set(th['cash'])
    diff = {k: sum(us['cash'].get(k, [[0], [0]])[1]) - sum(th['cash'].get(k, [[0], [0]])[1]) for k in keys}
    for k, v in diff.items():
        agg[k] += v
    top = sorted(diff.items(), key=lambda kv: kv[1])[:5]
    units = {k: (sum(us['cash'].get(k, [[0], [0]])[0]), sum(th['cash'].get(k, [[0], [0]])[0])) for k, _ in top}
    print(f"ep {ep} vs {th['label'][:16]:16s} final {us['money']:.0f} vs {th['money']:.0f} ({us['money']-th['money']:+.0f}) land us {us['quad_day']} them {th['quad_day']}")
    print("   worst:", ", ".join(f"{k} {v:+.0f} (u {units[k][0]}/{units[k][1]})" for k, v in top))
print(f"\nMEAN over {n} episodes (us - them):")
for k, v in sorted(agg.items(), key=lambda kv: kv[1])[:10]:
    print(f"   {k:24s} {v/n:+8.0f}")
for k, v in sorted(agg.items(), key=lambda kv: -kv[1])[:6]:
    print(f"   {k:24s} {v/n:+8.0f}")
