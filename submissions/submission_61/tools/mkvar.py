#!/usr/bin/env python3
"""Clone sub 59's pdF24_<ep> builds with the current rte.py and extra rte settings (the tape's own
recorded shops are passed as tape_shops, so the yarn annex / yarn_skip compare the world with the
tape's world).

    python submissions/submission_61/tools/mkvar.py TAG '{"annex": [6, 3, 1], "yarn_skip": 1}'
        -> submissions/submission_59/build/pd<TAG>_<ep>/main.py  (registered by gauntlet.py)
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
B59 = os.path.join(ROOT, 'submissions', 'submission_59', 'build')
OLD = "rte={'feed_guard': 24}"
HDR = '\n\nimport base64, json, zlib\n'
END = '\n_DATA=json.loads'
RTE_SRC = open(os.path.join(ROOT, 'submissions', 'submission_59', 'src', 'rte.py'), encoding='utf-8').read()

tag, extra = sys.argv[1], json.loads(sys.argv[2])
meta = json.load(open(os.path.join(os.path.dirname(HERE), 'runs', 'tapemeta.json')))
pick = json.load(open(os.path.join(ROOT, 'submissions', 'submission_59', 'runs', 'px_pick.json'), encoding='utf-8'))
for x in pick:
    src = open(os.path.join(B59, 'pdF24_%d' % x['ep'], 'main.py'), encoding='utf-8').read()
    assert src.count(OLD) == 1
    # pdF24 was built before the annex existed: swap in the current rte.py source
    a = src.index(HDR) + len(HDR)
    b = src.index(END)
    src = src[:a] + RTE_SRC + src[b:]
    rte = dict(feed_guard=24, **extra)
    if 'annex' in extra or 'yarn_skip' in extra:
        rte['tape_shops'] = meta[str(x['ep'])]['shops']
    d = os.path.join(B59, 'pd%s_%d' % (tag, x['ep']))
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'main.py'), 'w', encoding='utf-8').write(src.replace(OLD, 'rte=%r' % rte))
print('built', len(pick), 'pd%s_*' % tag)
