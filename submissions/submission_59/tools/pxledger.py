"""Per-item ledger in proxy worlds: candidate A vs candidate B, each in DSM's seat vs px_<ep>.
    python pxledger.py A B [N]    (A/B may be 'pd' for pd_<ep>)"""
import sys, json, collections
sys.path.insert(0, 'submissions/submission_59/tools')
import pledger, ow, gauntlet_fast


def job(args):
    a, ep, seed, seat = args
    ow.patch()
    name = 'pd_%d' % ep if a == 'pd' else a
    ags = [None, None]; ags[seat] = gauntlet_fast._agent(name); ags[1 - seat] = gauntlet_fast._agent('px_%d' % ep)
    led, units, m = pledger.run(seed, ags)
    if seat == 1:
        led, units, m = led[::-1], units[::-1], m[::-1]
    return led, units, m


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    A, B = sys.argv[1:3]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 33
    sel = json.load(open('submissions/submission_59/runs/px_pick.json', encoding='utf-8'))[:n]
    with ProcessPoolExecutor(11) as ex:
        ra = list(ex.map(job, [(A, x['ep'], x['seed'], x['dsm_seat']) for x in sel]))
        rb = list(ex.map(job, [(B, x['ep'], x['seed'], x['dsm_seat']) for x in sel]))
    for side, lab in ((0, 'SELF'), (1, 'OPP')):
        ca, ua, cb, ub = [collections.Counter() for _ in range(4)]
        for (l, u, _), (l2, u2, _) in zip(ra, rb):
            ca.update(l[side]); ua.update(u[side]); cb.update(l2[side]); ub.update(u2[side])
        print('==', lab, 'A-B per game; money A %.1fk B %.1fk' % (sum(r[2][side] for r in ra) / n / 1e3, sum(r[2][side] for r in rb) / n / 1e3))
        for k in sorted(set(ca) | set(cb), key=lambda k: -abs(ca[k] - cb[k])):
            d = (ca[k] - cb[k]) / n
            if abs(d) >= 200:
                print('  %-26s A %8.0f (%5.0f u)  B %8.0f (%5.0f u)  diff %+7.0f' % (k, ca[k] / n, ua[k] / n, cb[k] / n, ub[k] / n, d))
