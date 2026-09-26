"""Ledger in proxy worlds: cand A vs opp OA, cand B vs opp OB (cand in DSM's seat). 'pd'/'px' expand per world.
    python pxledger2.py A OA B OB [N]"""
import sys, json, collections
sys.path.insert(0, 'submissions/submission_59/tools')
import pledger, ow, gauntlet_fast


def nm(a, ep):
    return '%s_%d' % (a, ep) if a in ('pd', 'px') else a


def job(args):
    a, o, ep, seed, seat = args
    ow.patch()
    ags = [None, None]; ags[seat] = gauntlet_fast._agent(nm(a, ep)); ags[1 - seat] = gauntlet_fast._agent(nm(o, ep))
    led, units, m = pledger.run(seed, ags)
    if seat == 1:
        led, units, m = led[::-1], units[::-1], m[::-1]
    return led, units, m


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    A, OA, B, OB = sys.argv[1:5]; n = int(sys.argv[5]) if len(sys.argv) > 5 else 33
    sel = json.load(open('submissions/submission_59/runs/px_pick.json', encoding='utf-8'))[:n]
    with ProcessPoolExecutor(11) as ex:
        ra = list(ex.map(job, [(A, OA, x['ep'], x['seed'], x['dsm_seat']) for x in sel]))
        rb = list(ex.map(job, [(B, OB, x['ep'], x['seed'], x['dsm_seat']) for x in sel]))
    for side, lab in ((0, 'SELF'), (1, 'OPP')):
        ca, ua, cb, ub = [collections.Counter() for _ in range(4)]
        for (l, u, _), (l2, u2, _) in zip(ra, rb):
            ca.update(l[side]); ua.update(u[side]); cb.update(l2[side]); ub.update(u2[side])
        print('==', lab, 'A-B per game; money A %.1fk B %.1fk' % (sum(r[2][side] for r in ra) / n / 1e3, sum(r[2][side] for r in rb) / n / 1e3))
        for k in sorted(set(ca) | set(cb), key=lambda k: -abs(ca[k] - cb[k])):
            d = (ca[k] - cb[k]) / n
            if abs(d) >= 200:
                print('  %-26s A %8.0f (%5.0f u)  B %8.0f (%5.0f u)  diff %+7.0f' % (k, ca[k] / n, ua[k] / n, cb[k] / n, ub[k] / n, d))
