"""Submission 40 current layer: pump."""
from .bootstrap import _PUMP_CONSUMERS, _PUMP_FROM, _PUMP_MAX, _PUMP_TO
from .economics import _exact_market_price

# KAGGLE_BODY_START
def _mpc_town_demand(obs, step):
    count = sum(shop in _PUMP_CONSUMERS for shop in obs['town']['unlocked_shops']) if step % 4 == 0 else 0
    return count + (1 if step % 24 == 0 else 0)


def _wheat_price(curr_inv, params=None):
    return _exact_market_price('WHEAT', curr_inv, params)


def _simulate_lockstep_round_trip(inv_start, q, q_opp_buy, q_opp_sell, d_town, seat, params):
    curr_inv = inv_start
    cost = 0
    n_buy = max(q, q_opp_buy)
    for i in range(n_buy):
        if seat == 0 and i < q:
            curr_inv -= 1
            cost += _wheat_price(curr_inv, params)
        if seat == 1 and i < q_opp_buy:
            curr_inv -= 1
        if seat == 1 and i < q:
            curr_inv -= 1
            cost += _wheat_price(curr_inv, params)
        if seat == 0 and i < q_opp_buy:
            curr_inv -= 1

    curr_inv -= d_town

    rev = 0
    n_sell = max(q, q_opp_sell)
    for i in range(n_sell):
        if seat == 0 and i < q:
            p = _wheat_price(curr_inv, params)
            rev += p
            if p > 1:
                curr_inv += 1
        if seat == 1 and i < q_opp_sell:
            p = _wheat_price(curr_inv, params)
            if p > 1:
                curr_inv += 1
        if seat == 1 and i < q:
            p = _wheat_price(curr_inv, params)
            rev += p
            if p > 1:
                curr_inv += 1
        if seat == 0 and i < q_opp_sell:
            p = _wheat_price(curr_inv, params)
            if p > 1:
                curr_inv += 1

    return rev - cost


def _optimize_wheat_volume(obs, st, seat, step, room, cash_limit):
    if step < _PUMP_FROM or step > _PUMP_TO or step % 4 != 0 or step % 24 == 0:
        return 0
    num_wheat_shops = sum(s in _PUMP_CONSUMERS for s in obs['town']['unlocked_shops'])
    if num_wheat_shops == 0:
        return 0

    conf = st['confidence']
    d_town = _mpc_town_demand(obs, step)
    inv_start = int(obs['market']['inventory']['WHEAT'])
    params = obs['market'].get('params')

    q_max = min(_PUMP_MAX, room, cash_limit)
    if q_max < 5:
        return 0

    candidates = {0, q_max}
    for q in range(10, q_max + 1, 10):
        candidates.add(q)
    for q in (25, 40, 60, 80, 90):
        if q <= q_max:
            candidates.add(q)

    q_opp_buy = int(round(st['rival_buy_hat'])) if conf > 0.5 else 0
    q_opp_sell = int(round(st['rival_sell_hat'])) if conf > 0.5 else 0
    # No phantom-rival fallback: assuming a 40/40 rival pump without strong
    # evidence self-justifies entries vs opponents that never pump wheat
    # (loss ep.112014364: opp bought 193 wheat all game while we bought 6548).

    best_q = 0
    best_score = 0.0

    for q in sorted(candidates):
        if q == 0:
            continue
        pi_passive = _simulate_lockstep_round_trip(inv_start, q, 0, 0, d_town, seat, params)
        pi_active = _simulate_lockstep_round_trip(inv_start, q, q_opp_buy, q_opp_sell, d_town, seat, params)

        expected_pi = conf * pi_active + (1.0 - conf) * pi_passive
        downside = min(0.0, pi_active, pi_passive)
        score = expected_pi + 2.0 * downside

        # Per-unit hurdle: a round trip must earn >= $1/unit ex ante, otherwise
        # it burns queue slots and cash for churn (realized +$3.4/unit gross on
        # 6548 units still lost the game on opportunity cost).
        if score > best_score and expected_pi >= max(25.0, 1.0 * q):
            best_score = score
            best_q = q

    return best_q


