"""Appended to frozen v2f by build_order_bandit.py; experimental only."""
import base64 as _ob_b64
import io as _ob_io
import numpy as _ob_np

_ob_base_agent = agent
_ob_raw = _ob_np.load(_ob_io.BytesIO(_ob_b64.b64decode('ORDER_BANDIT_WEIGHTS')))
_ob_w = {k: _ob_raw[k] for k in _ob_raw.files}
_ob_op = {'HIRE': 1, 'BUY_LAND': 2, 'BUY_SEED': 3, 'BUY_PRODUCT': 4, 'BUY_ANIMAL': 5}
_ob_item = {v: i for i, v in enumerate(
    ('WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER', 'GOOSE', 'COW', 'SHEEP'))}


def _ob_predict(x):
    x = _ob_np.maximum(0, x @ _ob_w['layers.0.weight'].T + _ob_w['layers.0.bias'])
    x = _ob_np.maximum(0, x @ _ob_w['layers.2.weight'].T + _ob_w['layers.2.bias'])
    z = float((x @ _ob_w['layers.4.weight'].T + _ob_w['layers.4.bias']).item())
    return 1 / (1 + _ob_np.exp(-_ob_np.clip(z, -30, 30)))


def _ob_features(obs, market, j, variant, op, item, count, sheep, cow):
    me = int(obs['player'])
    own, opp = obs['farms'][me], obs['farms'][1-me]
    x = _ob_np.zeros(32, _ob_np.float32)
    x[variant] = 1
    x[3 + op - 1] = 1
    x[9 + item] = 1
    price_item = market[j][1] if op > 2 else 'WHEAT'
    x[21:] = [int(obs['step']) / 720, count / 30, own['money'] / 100000,
              opp['money'] / 100000, (1 + len(own.get('hands') or [])) / 16,
              sheep / 30, cow / 20, obs['market']['prices'].get(price_item, 0) / 200,
              j / 10, me, int(obs['step']) / 24]
    return x


def _ob_apply(obs, action):
    market = list(action.get('market') or [])
    own = obs['farms'][obs['player']]
    sheep = cow = 0
    for line in own['tiles']:
        for tile in line:
            if isinstance(tile, dict):
                sheep += tile.get('animal') == 'SHEEP'
                cow += tile.get('animal') == 'COW'
    best = (0.5, -1, -1)
    for j, order in enumerate(market):
        if not order or order[0] not in _ob_op:
            continue
        op = _ob_op[order[0]]
        item = _ob_item.get(order[1], 0) if op > 2 and len(order) > 1 else 0
        count = int(order[2]) if op > 2 and len(order) > 2 else 1
        for variant in range(1 if op <= 2 else 3):
            if variant == 1 and count <= 1 or variant == 2 and count >= 200:
                continue
            p = _ob_predict(_ob_features(obs, market, j, variant, op, item, count, sheep, cow))
            if p > best[0]:
                best = (p, j, variant)
    _, j, variant = best
    if j >= 0:
        if variant == 0:
            del market[j]
        elif variant == 1:
            market[j] = [market[j][0], market[j][1], max(1, int(market[j][2]) // 2)]
        else:
            market[j] = [market[j][0], market[j][1], min(200, int(market[j][2]) * 2)]
        action = dict(action)
        action['market'] = market
    return action


def agent(obs, config=None):
    return _ob_apply(obs, _ob_base_agent(obs, config))


def order_bandit_entrypoint(obs, config=None):
    """Keep the local gauntlet's last-callable loader on the wrapped agent."""
    return agent(obs, config)
