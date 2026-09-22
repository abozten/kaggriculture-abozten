"""Submission 40 current layer: sales."""
from .bootstrap import _BASE_PRICES, _SALE_FLOOR_FRAC, _SUB40C_REPORT, math
from .economics import _exact_market_price, _exact_sell_revenue, get_next_peak_step, get_step_town_drain

# KAGGLE_BODY_START
def _evaluate_sell_now_vs_wait(item, qty, current_inv, step, town_shops, st):
    v_exec, _ = _exact_sell_revenue(item, current_inv, qty)

    # Strictly-future peak step: if step % 4 == 1, compare against next peak step + 4
    next_peak = get_next_peak_step(step, strictly_future=True)

    inv_low = float(current_inv)
    inv_base = float(current_inv)
    inv_high = float(current_inv)

    for r in range(step, next_peak):
        phi = r % 4
        mu = float(st['flow_ema'][item][phi])
        sigma = math.sqrt(max(0.0, float(st['flow_var'][item][phi])))
        d_town = get_step_town_drain(item, r, town_shops)

        flow_low = mu - 1.0 * sigma
        flow_base = mu
        flow_high = mu + 1.5 * sigma

        inv_low = max(0.0, inv_low + flow_low - d_town)
        inv_base = max(0.0, inv_base + flow_base - d_town)
        inv_high = max(0.0, inv_high + flow_high - d_town)

    r_low, _ = _exact_sell_revenue(item, int(round(inv_low)), qty)
    r_base, _ = _exact_sell_revenue(item, int(round(inv_base)), qty)
    r_high, _ = _exact_sell_revenue(item, int(round(inv_high)), qty)

    # Downside-weighted risk evaluation (Q_0.20): higher rival flow -> higher market inventory -> lower revenue
    v_wait_risk = 0.20 * r_low + 0.50 * r_base + 0.30 * r_high
    return v_exec, v_wait_risk


def _search_best_marginal_quantity(item, available_qty, current_inv, step, town_shops, st,
                                   projected_cash, required_cash, projected_shed_count):
    if available_qty <= 0:
        return 0, 0.0, 0

    overhang = max(0, projected_shed_count - 85)
    deficit = max(0.0, required_cash - projected_cash)
    base_p = _BASE_PRICES.get(item, 50)

    best_q = 0
    best_v_exec = 0
    curr_i = current_inv
    total_rev = 0

    # Exhaustive marginal search over candidate quantities 1..available_qty
    for q in range(1, available_qty + 1):
        p = _exact_market_price(item, curr_i)
        if p > 1:
            curr_i += 1
        total_rev += p

        # Evaluate marginal viability:
        # 1. Capacity overflow (shed > 85) or Cash deficit (survival needs): always sell
        # 2. Healthy marginal price: p >= per-product floor (premiums with
        #    linear/sq glut curves hold out for drain recovery; staples keep 30%)
        # 3. Drain peak (%4 == 1) or end-of-season (>= 700): always sell
        # 4. Otherwise: price crashed, defer tail units for future town drain recovery
        if overhang >= q or deficit > total_rev:
            best_q = q
            best_v_exec = total_rev
        elif p >= max(2, int(base_p * _SALE_FLOOR_FRAC.get(item, 0.30))):
            best_q = q
            best_v_exec = total_rev
        elif step % 4 == 1 or step >= 700:
            best_q = q
            best_v_exec = total_rev
        else:
            break

    _SUB40C_REPORT['q_star_optimizations'] += 1
    if best_q > 0:
        val = float(best_v_exec) + 50.0
        return best_q, val, best_v_exec
    return 0, 0.0, 0


