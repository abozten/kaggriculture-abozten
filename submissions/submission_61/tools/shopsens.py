#!/usr/bin/env python3
"""Shop sensitivity of the DSM foresight tape: how exactly must shops 4-6 match the plan?

    python submissions/submission_61/tools/shopsens.py [VARIANT,...] [OPP=xtb_ridge4] [AGENT=F24]

pdF24_<ep> (DSM's own tape + feed guard, sub 59) plays OPP in each px_pick world. The base shop
sequence is the one realized in sub 59's K=6 depth run (recorded shops 1-6, decoy 7-8), so `base`
must reproduce dp_6 to the dollar. Each variant rewrites slots 4-6 (index 3-5) only:
  base   unchanged
  perm   slots 4-6 permuted (a non-identity order when one exists): right shops, wrong days
  near   each slot -> most demand-similar other shop (cos >= .5 on non-wheat demand), else kept
  far    each slot -> a random shop with zero demand overlap
  s4 s5 s6  only that one slot -> far
  late   shops arrive one reveal late (4<-far, 5<-4, 6<-5)
  early  shops arrive one reveal early (4<-5, 5<-6, 6<-far)
Weeds use the CRN stream (rg.py), so only the shop sequence differs between variants.
"""
import json, math, os, random, statistics as S, subprocess, sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SUB = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(SUB))
S59 = os.path.join(ROOT, 'submissions', 'submission_59', 'runs')
RUNS = os.path.join(SUB, 'runs')
for p in ('submission_58', 'submission_53'):
    sys.path.insert(0, os.path.join(ROOT, 'submissions', p, 'tools'))
sys.path.insert(0, ROOT)

DEMAND = {'BAKERY': {'EGG': 1}, 'PIZZA_SHOP': {'MILK': 1, 'TOMATO': 1}, 'BRUNCH_SPOT': {'EGG': 1, 'STRAWBERRY': 1},
          'YARN_STORE': {'WOOL': 2}, 'ICE_CREAM_SHOP': {'STRAWBERRY': 1, 'MILK': 1}, 'PET_CAFE': {'CARROT': 2},
          'SMOOTHIE_SHOP': {'STRAWBERRY': 1, 'MILK': 1},
          'FARMERS_MARKET': {'CARROT': 1, 'TOMATO': 1, 'STRAWBERRY': 1}}   # wheat ignored: staple, cheap
SHOPS = sorted(DEMAND)
VARIANTS = ['base', 'perm', 'near', 'far', 's4', 's5', 's6', 'late', 'early']


def cos(a, b):
    da, db = DEMAND[a], DEMAND[b]
    num = sum(da[k] * db.get(k, 0) for k in da)
    return num / math.sqrt(sum(v * v for v in da.values()) * sum(v * v for v in db.values()))


def near(s):
    best = max((x for x in SHOPS if x != s), key=lambda x: (cos(s, x), x))
    return best if cos(s, best) >= .5 else s


def far(s, rng):
    return rng.choice([x for x in SHOPS if cos(s, x) == 0])


def variant(seq, v, seed):
    rng = random.Random(seed * 31 + VARIANTS.index(v))
    q, o = list(seq), seq[3:6]
    if v == 'perm':
        for p in ([1, 2, 0], [2, 0, 1], [1, 0, 2], [0, 2, 1], [2, 1, 0]):
            if [o[i] for i in p] != o:
                q[3:6] = [o[i] for i in p]
                break
    elif v == 'near':
        q[3:6] = [near(s) for s in o]
    elif v == 'far':
        q[3:6] = [far(s, rng) for s in o]
    elif v in ('s4', 's5', 's6'):
        i = int(v[1]) - 1
        q[i] = far(seq[i], rng)
    elif v == 'late':
        q[3:6] = [far(o[0], rng), o[0], o[1]]
    elif v == 'early':
        q[3:6] = [o[1], o[2], far(o[2], rng)]
    return q


FORCED = {}


def patch():
    import rg
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    rg.crn_patch()
    if getattr(K, '_s61_ss', False):
        return
    FORCED.update({int(k): v for k, v in json.load(open(os.environ['SHOP_SEQ'])).items()})
    orig = K._end_of_day

    def eod(state, env, day):
        town = state[0].observation.town
        n = len(town['unlocked_shops'])
        orig(state, env, day)
        seq = FORCED.get(env.info.get('seed', 0))
        if seq is not None and len(town['unlocked_shops']) > n and n < len(seq):
            town['unlocked_shops'][n] = seq[n]
    K._end_of_day = eod
    K._s61_ss = True


def play(job):
    import gauntlet_fast
    return gauntlet_fast.play(tuple(job))


def run(v, opp, pick, base, ag='F24'):
    seqs = {x['seed']: variant(base[x['seed']], v, x['seed']) for x in pick}
    sp = os.path.join(RUNS, 'ss_%s_%s_shops.json' % (v, opp))
    json.dump({str(k): q for k, q in seqs.items()}, open(sp, 'w'))
    out = os.path.join(RUNS, 'ss_%s_%s.jsonl' % (v, opp) if ag == 'F24' else 'ss_%s_%s_%s.jsonl' % (v, opp, ag))
    jobs = []
    for x in pick:
        j = [None, None, x['seed']]; j[x['dsm_seat']] = 'pd%s_%d' % (ag, x['ep']); j[x['opp_seat']] = opp; jobs.append(j)
    done = {}
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            r = json.loads(l)
            if 'm' in r:
                done[r['seed']] = r
    todo = [j for j in jobs if j[2] not in done]
    if todo:
        os.environ['SHOP_SEQ'] = sp
        with ProcessPoolExecutor(11, initializer=patch) as ex, open(out, 'a', encoding='utf-8') as fo:
            for r in ex.map(play, todo):
                fo.write(json.dumps(r) + '\n'); fo.flush()
                if 'm' in r:
                    done[r['seed']] = r
    rows = {}
    for x in pick:
        r = done.get(x['seed'])
        if r is None:
            continue
        assert r['shops'] == seqs[x['seed']], (v, x['seed'], r['shops'], seqs[x['seed']])
        rows[x['seed']] = r['m'][x['dsm_seat']] - r['m'][x['opp_seat']]
    changed = sum(seqs[s][3:6] != base[s][3:6] for s in seqs)
    return rows, changed


def main():
    vs = sys.argv[1].split(',') if len(sys.argv) > 1 else VARIANTS
    opp = sys.argv[2] if len(sys.argv) > 2 else 'xtb_ridge4'
    ag = sys.argv[3] if len(sys.argv) > 3 else 'F24'
    os.makedirs(RUNS, exist_ok=True)
    pick = json.load(open(os.path.join(S59, 'px_pick.json'), encoding='utf-8'))
    base, ref = {}, {}
    for l in open(os.path.join(S59, 'dp_6_%s.jsonl' % opp), encoding='utf-8'):
        r = json.loads(l)
        base[r['seed']] = r['shops']; ref[r['seed']] = r['m']
    pick = [x for x in pick if x['seed'] in base]
    res = {}
    for v in vs:
        rows, changed = run(v, opp, pick, base, ag)
        res[v] = rows
        m = list(rows.values())
        line = '%-6s n=%3d changed %3d  margin %+6.2fk ± %.2fk  wins %3d' % (
            v, len(m), changed, S.mean(m) / 1e3, S.stdev(m) / len(m) ** .5 / 1e3, sum(x > 0 for x in m))
        if ag != 'F24':   # paired vs the plain foresight tape in the same worlds
            ref0 = run(v, opp, pick, base)[0]
            d = [rows[s] - ref0[s] for s in rows if s in ref0]
            line += '   vs F24 %+6.2fk ± %.2fk  flips +%d -%d' % (S.mean(d) / 1e3, S.stdev(d) / len(d) ** .5 / 1e3,
                sum(rows[s] > 0 >= ref0[s] for s in rows), sum(rows[s] <= 0 < ref0[s] for s in rows))
        elif v != 'base' and 'base' in res:
            d = [rows[s] - res['base'][s] for s in rows if s in res['base']]
            line += '   vs base %+6.2fk ± %.2fk' % (S.mean(d) / 1e3, S.stdev(d) / len(d) ** .5 / 1e3)
        print(line, flush=True)
        if v == 'base' and ag == 'F24':
            bad = [s for s, x in pick_map(pick).items() if s in rows and rows[s] != ref[s][x['dsm_seat']] - ref[s][x['opp_seat']]]
            print('  parity vs dp_6: %d/%d mismatches' % (len(bad), len(rows)), flush=True)


def pick_map(pick):
    return {x['seed']: x for x in pick}


if __name__ == '__main__':
    main()
