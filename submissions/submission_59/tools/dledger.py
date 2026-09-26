"""Ledger for shop-foresight depth: pdF24 vs OPP with all recorded shops (A) vs only the first K (B, decoy suffix).
    python dledger.py K [OPP=xtb_ridge4] [N=50]   (run from repo root)"""
import sys, json, collections, os
sys.path.insert(0, 'submissions/submission_59/tools')
import pledger, ow, gauntlet_fast
PICK = 'submissions/submission_59/runs/px_pick.json'


def job(args):
    k, o, ep, seed, seat = args
    os.environ['DECOY'] = PICK
    ow.patch(); ow.SHOP_K = k
    ags = [None, None]; ags[seat] = gauntlet_fast._agent('pdF24_%d' % ep); ags[1 - seat] = gauntlet_fast._agent(o)
    led, units, m = pledger.run(seed, ags)
    if seat == 1:
        led, units, m = led[::-1], units[::-1], m[::-1]
    return led, units, m


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    K = int(sys.argv[1]); O = sys.argv[2] if len(sys.argv) > 2 else 'xtb_ridge4'; n = int(sys.argv[3]) if len(sys.argv) > 3 else 50
    sel = json.load(open(PICK, encoding='utf-8'))[:n]
    with ProcessPoolExecutor(11) as ex:
        ra = list(ex.map(job, [(99, O, x['ep'], x['seed'], x['dsm_seat']) for x in sel]))
        rb = list(ex.map(job, [(K, O, x['ep'], x['seed'], x['dsm_seat']) for x in sel]))
    import pickle
    pickle.dump(dict(sel=sel, ra=[(dict(l[0]), dict(l[1]), m) for l, u, m in ra], rb=[(dict(l[0]), dict(l[1]), m) for l, u, m in rb]),
                open('submissions/submission_59/runs/dledger%d_%s.pkl' % (K, O), 'wb'))
    for side, lab in ((0, 'SELF'), (1, 'OPP')):
        ca, ua, cb, ub = [collections.Counter() for _ in range(4)]
        for (l, u, _), (l2, u2, _) in zip(ra, rb):
            ca.update(l[side]); ua.update(u[side]); cb.update(l2[side]); ub.update(u2[side])
        print('==', lab, 'A(all shops)-B(K=%d) per game; money A %.1fk B %.1fk' % (K, sum(r[2][side] for r in ra) / n / 1e3, sum(r[2][side] for r in rb) / n / 1e3))
        for k in sorted(set(ca) | set(cb), key=lambda k: -abs(ca[k] - cb[k])):
            d = (ca[k] - cb[k]) / n
            if abs(d) >= 150:
                print('  %-26s A %8.0f (%5.0f u)  B %8.0f (%5.0f u)  diff %+7.0f' % (k, ca[k] / n, ua[k] / n, cb[k] / n, ub[k] / n, d))
