"""Submission 40 current layer: state."""
from .bootstrap import _ALL_PRODUCTS, _MPC_STATES
from .economics import get_step_town_drain

# KAGGLE_BODY_START
def _mpc_state(obs):
    seat = int(obs['player'])
    step = int(obs['step'])
    st = _MPC_STATES.get(seat)
    if st is None or step <= st.get('last_step', -1):
        st = _MPC_STATES[seat] = {
            'last_step': -1,
            'prev_inv': {p: 10000 for p in _ALL_PRODUCTS},
            'prev_own_buys': {p: 0 for p in _ALL_PRODUCTS},
            'prev_own_sells': {p: 0 for p in _ALL_PRODUCTS},
            'prev_shops': (),
            'rival_buy_hat': 0.0,
            'rival_sell_hat': 0.0,
            'flow_ema': {p: [0.0, 0.0, 0.0, 0.0] for p in _ALL_PRODUCTS},
            'flow_var': {p: [1.0, 1.0, 1.0, 1.0] for p in _ALL_PRODUCTS},
            'confidence': 0.0,
            'held': 0,
            'bought_step': -1,
            'requested_entry': 0,
            'entry_pre_market_wheat': 0,
            'entry_step': -1,
            'pending_unwind': 0,
            'unwind_step': -1,
            'shed_before': 0,
            'repairs': {},
            'deferred_sales': [],
        }
    return st


def _sub40c_flow_update(obs, st):
    step = int(obs['step'])
    town_shops = obs['town'].get('unlocked_shops', []) or []
    curr_market_inv = obs['market'].get('inventory', {}) or {}
    seat = int(obs['player'])

    if st['last_step'] == step - 1:
        prev_s = step - 1
        prev_phase = prev_s % 4
        for item in _ALL_PRODUCTS:
            inv_now = int(curr_market_inv.get(item, 10000))
            inv_prev = int(st['prev_inv'].get(item, 10000))
            own_buys = int(st['prev_own_buys'].get(item, 0))
            own_sells = int(st['prev_own_sells'].get(item, 0))
            if own_buys or own_sells:
                # Emitted orders are commitments, not confirmed fills. Field
                # deposits and pickups make the shed delta ambiguous, so this
                # observation cannot identify the rival's contribution.
                continue
            d_town = get_step_town_drain(item, prev_s, st['prev_shops'])

            # Reconstruct net rival flow (signed: positive = rival net sells, negative = rival net buys)
            rival_flow = (inv_now - inv_prev) - own_sells + own_buys + d_town

            if item == 'WHEAT':
                if prev_phase == 0:  # Rival pump entry phase
                    rival_buy = max(0.0, -float(rival_flow))
                    st['rival_buy_hat'] = 0.65 * st['rival_buy_hat'] + 0.35 * rival_buy
                    if rival_buy >= 20.0:
                        st['confidence'] = min(1.0, st['confidence'] + 0.5)
                elif prev_phase == 1:  # Rival pump unwind phase
                    rival_sell = max(0.0, float(rival_flow))
                    st['rival_sell_hat'] = 0.65 * st['rival_sell_hat'] + 0.35 * rival_sell
                    if rival_sell >= 20.0:
                        st['confidence'] = min(1.0, st['confidence'] + 0.5)

            alpha = 0.25
            old_mu = st['flow_ema'][item][prev_phase]
            diff = float(rival_flow) - old_mu
            st['flow_ema'][item][prev_phase] = old_mu + alpha * diff
            old_var = st['flow_var'][item][prev_phase]
            st['flow_var'][item][prev_phase] = max(0.01, (1.0 - alpha) * old_var + alpha * (diff * diff))

        if step % 4 == 0:
            st['confidence'] *= 0.85

    st['last_step'] = step
    st['prev_shops'] = tuple(town_shops)
    for item in _ALL_PRODUCTS:
        st['prev_inv'][item] = int(curr_market_inv.get(item, 10000))
        st['prev_own_buys'][item] = 0
        st['prev_own_sells'][item] = 0


