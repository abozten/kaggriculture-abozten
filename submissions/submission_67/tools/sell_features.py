"""Shared features for the small late-sale residual model."""
import numpy as np

BASE = np.array([25, 35, 60, 120, 250, 50, 160, 200, 100], np.float32)
PRODUCTS = ['WHEAT', 'CARROT', 'TOMATO', 'STRAWBERRY', 'MELON', 'EGG', 'MILK', 'WOOL', 'FERTILIZER']


def features(row):
    """The C++ oracle CSV row or an equivalent runtime observation dict."""
    item = int(row['item'])
    onehot = np.zeros(9, np.float32)
    onehot[item] = 1
    step = float(row['step'])
    own, opp = float(row['own_money']), float(row['opp_money'])
    return np.concatenate((onehot, np.array([
        step / 720, (719 - step) / 360, float(row['stock']) / 50,
        float(row['price']) / BASE[item], (float(row['market_inv']) - 10000) / 500,
        np.log1p(max(own, 0)) / 12, np.log1p(max(opp, 0)) / 12,
        (own - opp) / 50000, float(row['own_units']) / 16, float(row['opp_units']) / 16,
        float(row['own_sheep']) / 30, float(row['opp_sheep']) / 30,
        float(row['own_cow']) / 20, float(row['opp_cow']) / 20,
        float(row['shops']) / 8,
    ], np.float32)))


def runtime_rows(obs, action):
    """Available add-sale decisions before the turn's farm and market actions."""
    me = obs['player']
    own, opp = obs['farms'][me], obs['farms'][1-me]
    existing = {a[1] for a in action.get('market', []) if a and a[0] == 'SELL'}
    counts = []
    for farm in (own, opp):
        c = {'SHEEP': 0, 'COW': 0}
        for line in farm['tiles']:
            for tile in line:
                if isinstance(tile, dict) and tile.get('animal') in c:
                    c[tile['animal']] += 1
        counts.append(c)
    rows = []
    for item, name in enumerate(PRODUCTS):
        stock = int((obs['private'].get('shed') or {}).get(name, 0) or 0)
        if stock <= 0 or name in existing:
            continue
        rows.append(dict(item=item, name=name, step=int(obs['step']), stock=stock,
                         price=obs['market']['prices'][name], market_inv=obs['market']['inventory'][name],
                         own_money=own['money'], opp_money=opp['money'],
                         own_units=1+len(own.get('hands') or []), opp_units=1+len(opp.get('hands') or []),
                         own_sheep=counts[0]['SHEEP'], opp_sheep=counts[1]['SHEEP'],
                         own_cow=counts[0]['COW'], opp_cow=counts[1]['COW'],
                         shops=len(obs['town']['unlocked_shops'])))
    return rows
