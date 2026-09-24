"""Offline front-run detector over ladder replays (our seat = team match).
Event: the rival sold >= 2 units of a watched item into the book (flow identity, exact above
the $1 floor) while our shed still held >= 2 after the market. Mirrors px_layer's gate."""
import json, glob, sys, collections
from kaggle_environments.envs.kaggriculture.kaggriculture import market_price
W = ('STRAWBERRY', 'MILK', 'WOOL')
SHOP = {'BAKERY': ('EGG', 'WHEAT'), 'PIZZA_SHOP': ('MILK', 'TOMATO', 'WHEAT'), 'BRUNCH_SPOT': ('EGG', 'WHEAT', 'STRAWBERRY'),
        'YARN_STORE': ('WOOL',), 'ICE_CREAM_SHOP': ('STRAWBERRY', 'MILK', 'WHEAT'), 'PET_CAFE': ('CARROT',),
        'SMOOTHIE_SHOP': ('STRAWBERRY', 'MILK'), 'FARMERS_MARKET': ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY')}


def draw(shops, step, item):
    n = 0
    if step % 4 == 0:
        for s in shops:
            it = SHOP.get(s, ())
            if item in it:
                n += 2 if len(it) == 1 else 1
    return n + (1 if step % 24 == 0 else 0)


def events(st, me, upto=504):
    out = []
    for t in range(1, min(len(st), upto + 1)):
        o0 = st[t - 1][me]['observation']; o1 = st[t][me]['observation']
        s = t - 1
        if s < 192:
            continue
        for it in W:
            p0 = o0['market']['prices'][it]
            if p0 <= 1:
                continue
            sh0 = o0['private']['shed'].get(it, 0); sh1 = o1['private']['shed'].get(it, 0)
            a = st[t][me].get('action') or {}
            req = sum(int(m[2]) for m in (a.get('market') or []) if isinstance(m, list) and len(m) > 2 and m[0] == 'SELL' and m[1] == it)
            own = min(req, sh0 + 30) if req else 0
            own = min(own, max(0, sh0 - sh1 + 30))  # upper bound; refined below
            # own sales entering the book: replay our lot at the pre-market level
            inv0 = o0['market']['inventory'][it]
            lv = inv0; k = 0
            own_units = max(0, min(req, sh0 + max(0, sh1 - sh0) + 50)) if req else 0
            # exact own executed = what left the shed via the market: sh0 + drops - sh1; drops unknown -> use req clipped by sh0+drops
            own_units = min(req, max(0, sh0 + (sh1 - sh0 if sh1 > sh0 else 0))) if req else 0
            while k < own_units:
                p = market_price(it, lv)
                if p > 1:
                    lv += 1
                k += 1
            sold = o1['market']['inventory'][it] - inv0 + draw(o0['town']['unlocked_shops'], s, it) - (lv - inv0)
            if sold >= 2 and sh1 >= 2:
                out.append((s, it, sold, sh1))
    return out


if __name__ == '__main__':
    team = 'abozten'
    res = []
    for f in glob.glob(sys.argv[1]):
        d = json.load(open(f)); t = d['info']['TeamNames']; st = d['steps']
        me = [i for i in (0, 1) if team in t[i].lower()]
        if len(me) != 1:
            continue
        me = me[0]
        m = [st[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
        ev = events(st, me)
        n480 = sum(1 for e in ev if e[0] < 504)
        arm = next((e[0] for i, e in enumerate(ev) if i + 1 >= 4), None)
        res.append((m[me] - m[1 - me], t[1 - me], n480, arm))
    res.sort()
    for r in res[:20]:
        print(f"margin {r[0]:+7.0f} vs {r[1][:18]:18s} events<504 {r[2]:3d} arm@ {r[3]}")
    armed = [r for r in res if r[3] is not None]
    print(f"\n{len(res)} games; gate would arm in {len(armed)}; losses armed {sum(1 for r in armed if r[0] < 0)}/{sum(1 for r in res if r[0] < 0)}")
    print("armed games margins:", sorted(round(r[0]) for r in armed))
