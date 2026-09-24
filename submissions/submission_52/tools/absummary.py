import json, sys
for tag in sys.argv[1:]:
    rows = [json.loads(l) for l in open(f'submissions/submission_52/validation/ab_{tag}.jsonl', encoding='utf-8')]
    rows.sort(key=lambda r: r['ep'])
    m = [r['ours'].get('money', 0) for r in rows]; ref = [r['ref']['money'] for r in rows]
    lab = [r['ours'].get('labor', {}) for r in rows]
    print(f"{tag:10s} sub52 {[round(x) for x in m]} mean {round(sum(m) / len(m))} | DSM mean {round(sum(ref) / len(ref))}"
          f" | eff {[l.get('eff') for l in lab]} mpo {[l.get('mpo') for l in lab]} units {[l.get('units') for l in lab]}"
          f" | milk {[r['ours']['items']['MILK'][0] for r in rows]} wool {[r['ours']['items']['WOOL'][0] for r in rows]} wheat {[r['ours']['items']['WHEAT'][0] for r in rows]}")
