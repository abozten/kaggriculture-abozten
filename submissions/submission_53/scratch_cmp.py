import contextlib, io, os, sys, json, collections
sys.path.insert(0, 'submissions/submission_53/tools')
import gauntlet
from kaggle_environments import make
a = gauntlet._agent('px'); b = gauntlet._agent('cha22'); G = a.__globals__
with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
    env = make("kaggriculture", configuration={"seed": 6200001, "episodeSteps": 720}, debug=True)
    env.run([a, b])
st = G['_PX_STATES'][0]
r = [json.loads(l) for l in open('submissions/submission_53/runs/salelog_px.jsonl')][-1]
for item in ('WOOL','STRAWBERRY'):
    true = collections.Counter(); ours = collections.Counter()
    for s in r['sales']:
        if s[2] == item and s[3] > 1:
            (true if s[1] == 1 else ours)[s[0]] += 1
    est = collections.Counter(dict((s, n) for s, n in st['sales'][item]))
    keys = sorted(set(true) | set(est))
    bad = [(k, true.get(k, 0), est.get(k, 0), ours.get(k,0)) for k in keys if true.get(k, 0) != est.get(k, 0)]
    print(item, 'true', sum(true.values()), 'est', sum(est.values()), 'mismatch turns', len(bad), 'of', len(keys))
    print(bad[:25])
