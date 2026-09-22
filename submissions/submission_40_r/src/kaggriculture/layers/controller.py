"""Submission 40 current layer: controller."""
from .bootstrap import FarmView, _ALL_PRODUCTS, _PUMP_FROM, _PUMP_TO, _SUB39_ACCESS, _SUB40C_REPORT, _is_noop, projected_shed
from .liquidity import _calculate_required_liquidity
from .reserves import _get_cash_reserve, _get_shed_reserve
from .pump import _optimize_wheat_volume
from .orders import _sub40c_compile_orders
from .state import _sub40c_flow_update

# KAGGLE_BODY_START
def _sub40_controller(obs, action, st):
    result = dict(action)
    step = int(obs['step'])
    day = step // 24
    seat = int(obs['player'])
    farm = obs['farms'][seat]
    private = obs['private']
    shed = private.get('shed', {}) or {}
    prices = obs['market']['prices']
    town_shops = obs['town'].get('unlocked_shops', []) or []
    market_inv = obs['market'].get('inventory', {}) or {}
    unlocked_quads = farm.get('unlocked_quadrants', []) or []
    hires_today = int(farm.get('hires_today', 0) or 0)

    # 1. Update opponent flow tracking net of own fills and town drain
    _sub40c_flow_update(obs, st)

    # 2. Field worker repairs & accelerated perishable offloading
    positions = [farm['farmer'], *farm['hands']]
    workers = [list(result.get('farmer') or ['PASS']), *[list(h) for h in result.get('hands') or []]]
    workers += [['PASS']] * (len(positions) - len(workers))

    accelerated = {}
    for actor in range(min(len(workers), len(positions))):
        pos = tuple(positions[actor])
        command = workers[actor]
        tile = farm['tiles'][pos[1]][pos[0]]
        inv = private['inventories'][actor] if actor < len(private['inventories']) else {}

        # Animal placement repair
        pending = st['repairs'].get(actor)
        if pending and (pending[0] != pos or pending[2] != day):
            del st['repairs'][actor]
            pending = None

        has_animal = isinstance(tile, dict) and bool(tile.get('animal'))
        target_animal = None
        if len(command) >= 2 and command[0] == 'PLACE' and command[1] in ('GOOSE', 'COW', 'SHEEP') and inv.get(command[1], 0) > 0:
            target_animal = command[1]

        if target_animal and not has_animal and tile != 'LOCKED':
            wanted = 'COOP' if target_animal == 'GOOSE' else 'PASTURE'
            if not isinstance(tile, dict) or tile.get('kind') != wanted:
                st['repairs'][actor] = (pos, target_animal, day)
                workers[actor] = ['BUILD_' + wanted] if tile is None else ['DIG']
                _SUB40C_REPORT['animal_repairs'] += 1
            elif not has_animal:
                workers[actor] = ['PLACE', target_animal]
                if actor in st['repairs']:
                    del st['repairs'][actor]
        elif pending and inv.get(pending[1], 0) > 0 and _is_noop(command, tile, inv, private['seeds'], pos, 10):
            wanted = 'COOP' if pending[1] == 'GOOSE' else 'PASTURE'
            if isinstance(tile, dict) and tile.get('kind') == wanted and not has_animal:
                workers[actor] = ['PLACE', pending[1]]
                del st['repairs'][actor]
            elif tile is None:
                workers[actor] = ['BUILD_' + wanted]

        # Accelerated deposits on idle pass/noop near shed
        if pos in _SUB39_ACCESS and _is_noop(command, tile, inv, private['seeds'], pos, 10):
            for item in sorted(('MILK', 'WOOL', 'STRAWBERRY', 'MELON', 'EGG', 'CARROT', 'TOMATO'),
                               key=lambda k: -inv.get(k, 0) * prices.get(k, 0)):
                qty = inv.get(item, 0)
                if qty > 0:
                    workers[actor] = ['PLACE', item, qty]
                    accelerated[item] = accelerated.get(item, 0) + qty
                    _SUB40C_REPORT['perishable_deposits'] += 1
                    break

    # 3. Sequential Seed Feasibility Guard
    remaining_seeds = dict(private['seeds'])
    for actor, cmd in enumerate(workers):
        if cmd and cmd[0] == 'PLANT' and len(cmd) > 1:
            crop = cmd[1]
            if remaining_seeds.get(crop, 0) > 0:
                remaining_seeds[crop] -= 1
            else:
                workers[actor] = ['PASS']
                _SUB40C_REPORT['seed_shortfalls'] += 1

    result['farmer'], result['hands'] = workers[0], workers[1:]
    market = [list(o) for o in (result.get('market') or [])]

    # 4. Bounded sell of newly deposited goods
    if accelerated:
        stock = projected_shed(result, FarmView(obs))
        for item, qty in accelerated.items():
            if int(prices.get(item, 0)) >= 2:
                planned = sum(max(0, int(o[2])) for o in market if len(o) >= 3 and o[:2] == ['SELL', item])
                avail = min(qty, max(0, int(stock.get(item, 0)) - planned))
                if avail > 0 and len(market) < 10:
                    market.append(['SELL', item, avail])

    # 5. Two-Stage Pump Entry Fill Reconciliation
    current_wheat = int(shed.get('WHEAT', 0))
    if st['entry_step'] == step - 1 and st['requested_entry'] > 0:
        actual_bought = max(0, current_wheat - st['entry_pre_market_wheat'])
        st['held'] = min(st['requested_entry'], actual_bought)
        st['bought_step'] = step - 1 if st['held'] > 0 else -1
        st['requested_entry'] = 0
        st['entry_step'] = -1

    # 6. Pump Unwind State Machine with Partial Fill Reconciliation
    if st['pending_unwind'] > 0:
        confirmed_sell_fill = max(0, st['shed_before'] - current_wheat)
        confirmed = min(st['pending_unwind'], confirmed_sell_fill)
        st['held'] = max(0, st['held'] - confirmed)
        st['pending_unwind'] -= confirmed
        if st['pending_unwind'] == 0:
            st['bought_step'] = -1
        else:
            st['unwind_step'] = step

    if st['bought_step'] == step - 1 and st['held'] > 0:
        held_actual = min(st['held'], current_wheat)
        if held_actual > 0:
            market.append(['SELL', 'WHEAT', held_actual])
            st['pending_unwind'] = held_actual
            st['shed_before'] = current_wheat
            st['unwind_step'] = step
            st['bought_step'] = -1
            _SUB40C_REPORT['unwind_sells'] += 1
            _SUB40C_REPORT['unwind_units'] += held_actual

    # 7. Profit-Optimized Wheat Pump Entry
    can_pump = (step >= _PUMP_FROM and step <= _PUMP_TO and step % 4 == 0 and step % 24 != 0)
    has_wheat_order = any(len(o) >= 3 and o[1] == 'WHEAT' and o[0] in ('SELL', 'BUY_PRODUCT') for o in market)
    # Real goods first: a wheat round trip costs queue slots and cash. While
    # premium stock waits (or deferred crash sales are pending), pumping wheat
    # crowds out the sales that actually win games (ep.112014364).
    # Real goods first: a wheat round trip costs queue slots and cash. While
    # premium stock waits (or deferred crash sales are pending), pumping wheat
    # crowds out the sales that actually win games (ep.112014364).
    _premium_waiting = 0
    try:
        _entry_stock = projected_shed(result, FarmView(obs))
        _premium_waiting = sum(int(_entry_stock.get(p, 0) or 0) for p in ('MILK', 'WOOL', 'STRAWBERRY', 'MELON', 'EGG'))
    except Exception:
        _premium_waiting = 0
    _has_deferred = bool(st.get('deferred_sales'))
    if can_pump and (_has_deferred or _premium_waiting >= 15):
        _SUB40C_REPORT['pump_skips'] += 1
        can_pump = False
    if can_pump and len(market) < 10 and not has_wheat_order and st['bought_step'] == -1 and st['pending_unwind'] == 0 and st['requested_entry'] == 0:
        stock_proj = projected_shed(result, FarmView(obs))
        shed_reserve = _get_shed_reserve(step)
        cash_reserve = _get_cash_reserve(step)

        room = max(0, 100 - sum(stock_proj.values()) - shed_reserve)
        price_wheat_est = int(prices.get('WHEAT', 25)) + 3
        cash_limit = max(0, int((float(farm['money']) - cash_reserve) / max(1, price_wheat_est)))

        q_star = _optimize_wheat_volume(obs, st, seat, step, room, cash_limit)
        if q_star > 0:
            market.append(['BUY_PRODUCT', 'WHEAT', q_star])
            st['requested_entry'] = q_star
            st['entry_pre_market_wheat'] = int(stock_proj.get('WHEAT', 0))
            st['entry_step'] = step
            st['shed_before'] = current_wheat
            _SUB40C_REPORT['pump_buys'] += 1
            _SUB40C_REPORT['pump_units'] += q_star
        else:
            _SUB40C_REPORT['pump_skips'] += 1

    # 8. Sub 40C Stateful Marginal Economic Compiler
    stock_proj = projected_shed(result, FarmView(obs))
    required_cash = _calculate_required_liquidity(farm['tiles'], shed, step)
    result['market'] = _sub40c_compile_orders(
        raw_market=market,
        projected_stock=stock_proj,
        step=step,
        prices=prices,
        market_inv=market_inv,
        cash=float(farm['money']),
        required_cash=required_cash,
        town_shops=town_shops,
        farm_tiles=farm['tiles'],
        unlocked_quads=unlocked_quads,
        hires_today=hires_today,
        st=st,
    )

    # 9. Record actual market order commitments for rival fill reconstruction
    for o in result['market']:
        if len(o) >= 3 and o[0] == 'BUY_PRODUCT' and o[1] in _ALL_PRODUCTS:
            st['prev_own_buys'][o[1]] = st['prev_own_buys'].get(o[1], 0) + int(o[2])
        elif len(o) >= 3 and o[0] == 'SELL' and o[1] in _ALL_PRODUCTS:
            st['prev_own_sells'][o[1]] = st['prev_own_sells'].get(o[1], 0) + int(o[2])

    return result


