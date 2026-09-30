"""Summarize only complete, valid paired seed/opponent/seat games."""
import json
from pathlib import Path

import run as R
import gauntlet as G


if __name__=='__main__':
    path=R.OUT/'games_vit2_v4df.jsonl'
    args=dict(expected_seeds=G.SEEDS,expected_arms=['parent','stateless','temporal'],expected_opps=['vit2','v4df'])
    parent=G.E.summarize(path,baseline='parent',**args)
    control=G.E.summarize(path,baseline='stateless',**args)
    old=[json.loads(s) for s in (R.OUT/'games.jsonl').read_text().splitlines()]
    result=dict(status='experimental_not_promoted',parent=parent,stateless_control=control,
                older_vit=G.summarize(old),imitation=json.loads((R.OUT/'report.json').read_text()),
                causality=json.loads((R.OUT/'causality.json').read_text()))
    R.X.atomic_json(R.OUT/'comparison.json',result)
    for tag,summary in [('parent',parent),('stateless',control)]:
        print(tag,'reference:')
        for r in summary['paired']:
            if r['opp']=='ALL':print(r)
