"""Submission 40 current layer: orders."""
from .bootstrap import PRIORITY_CONFIRMED_PUMP_UNWIND, PRIORITY_SURVIVAL, _ALL_PRODUCTS, _EQ_ITEMS, _SUB40C_REPORT, _fib
from .economics import _exact_buy_cost, _exact_buy_fill, _exact_market_price, _exact_sell_revenue, get_next_peak_step
from .sales import _search_best_marginal_quantity

# KAGGLE_BODY_START
def _exact_order_cost(o, bank, unlocked_quads, hires_today, market_inv, prices):
    op = o[0]
    if op == 'BUY_LAND':
        extra = max(0, len(unlocked_quads) - 1)
        return (1000, 2000, 4000)[min(2, extra)] if extra < 3 else float('inf')
    elif op == 'BUY_ANIMAL':
        animal = o[1] if len(o) > 1 else 'GOOSE'
        qty = int(o[2]) if len(o) > 2 else 1
        unit_cost = {'GOOSE': 300, 'COW': 400, 'SHEEP': 500}.get(animal, 400)
        return unit_cost * qty
    elif op == 'HIRE':
        return _fib(hires_today)
    elif op == 'BUY_SEED':
        crop = o[1] if len(o) > 1 else 'WHEAT'
        qty = int(o[2]) if len(o) > 2 else 1
        unit_cost = {'WHEAT': 10, 'CARROT': 20, 'TOMATO': 50, 'STRAWBERRY': 100, 'MELON': 80}.get(crop, 20)
        return unit_cost * qty
    elif op == 'BUY_PRODUCT':
        item = o[1] if len(o) > 1 else 'WHEAT'
        qty = int(o[2]) if len(o) > 2 else 1
        if item not in ('WHEAT', 'FERTILIZER'):
            return float('inf')
        return _exact_buy_cost(item, market_inv.get(item, 10000), qty)[0]
    return 0


def _satisfy_funding_dependencies(selected, cash, unlocked_quads, hires_today, market_inv, prices, shed=None):
    running_bank = float(cash)
    curr_inv = dict(market_inv)
    curr_hires = int(hires_today)
    curr_quads = list(unlocked_quads)
    curr_shed_count = sum((shed or {}).values())

    remaining = [list(o) for o in selected]
    final_sequence = []

    while remaining:
        cand = remaining[0]
        cost = _exact_order_cost(cand, running_bank, curr_quads, curr_hires, curr_inv, prices)
        if cand[0] == 'SELL' or running_bank >= cost:
            order = remaining.pop(0)
            final_sequence.append(order)
            if order[0] == 'SELL' and len(order) >= 3 and order[1] in curr_inv:
                rev, new_i = _exact_sell_revenue(order[1], curr_inv[order[1]], int(order[2]))
                curr_inv[order[1]] = new_i
                running_bank += rev
                curr_shed_count = max(0, curr_shed_count - int(order[2]))
            elif order[0] == 'BUY_PRODUCT' and len(order) >= 3 and order[1] in curr_inv:
                spent, next_inv, filled = _exact_buy_fill(
                    order[1], curr_inv[order[1]], int(order[2]),
                    max(0, running_bank), max(0, 100 - curr_shed_count))
                running_bank -= spent
                curr_inv[order[1]] = next_inv
                curr_shed_count += filled
            elif order[0] == 'BUY_ANIMAL' and len(order) >= 3:
                filled = min(int(order[2]), max(0, 100 - curr_shed_count))
                running_bank -= _exact_order_cost(
                    ['BUY_ANIMAL', order[1], filled], running_bank,
                    curr_quads, curr_hires, curr_inv, prices)
                curr_shed_count += filled
            else:
                running_bank -= cost
                if order[0] == 'HIRE':
                    curr_hires += 1
                elif order[0] == 'BUY_LAND':
                    curr_quads.append("EXTRA")
        else:
            # Look for subsequent funding SELL in remaining orders
            sell_idx = next((i for i, o in enumerate(remaining) if o[0] == 'SELL'), None)
            if sell_idx is not None:
                funding_sale = remaining.pop(sell_idx)
                final_sequence.append(funding_sale)
                if len(funding_sale) >= 3 and funding_sale[1] in curr_inv:
                    rev, new_i = _exact_sell_revenue(funding_sale[1], curr_inv[funding_sale[1]], int(funding_sale[2]))
                    curr_inv[funding_sale[1]] = new_i
                    running_bank += rev
                    curr_shed_count = max(0, curr_shed_count - int(funding_sale[2]))
                _SUB40C_REPORT['dependency_dag_edges'] += 1
            else:
                # If cand is survival feed, NEVER DROP IT!
                is_survival = (cand[0] == 'BUY_PRODUCT' and len(cand) >= 2 and cand[1] == 'WHEAT')
                if is_survival:
                    order = remaining.pop(0)
                    final_sequence.append(order)
                    spent, next_inv, filled = _exact_buy_fill(
                        order[1], curr_inv[order[1]], int(order[2]),
                        max(0, running_bank), max(0, 100 - curr_shed_count))
                    running_bank -= spent
                    curr_inv[order[1]] = next_inv
                    curr_shed_count += filled
                else:
                    # Infeasible discretionary purchase: prune order rather than allowing negative bank balance!
                    remaining.pop(0)
                    _SUB40C_REPORT['infeasible_buys_pruned'] += 1

    return final_sequence


def _sub40c_compile_orders(raw_market, projected_stock, step, prices, market_inv,
                           cash, required_cash, town_shops, farm_tiles, unlocked_quads, hires_today, st):
    # 0. Sub-24 Opening Guard (preserves calibrated early washes and hires)
    if step < 24:
        return raw_market[:10]

    # 1. State setup
    state_bank = float(cash)
    state_shed = dict(projected_stock)
    state_market_inv = {p: int(market_inv.get(p, 10000)) for p in _ALL_PRODUCTS}
    state_hires = int(hires_today)
    state_quads = list(unlocked_quads)

    # 2. Normalize raw orders & Reconcile persistent deferred sales
    raw_intents = []
    for slot_idx, raw in enumerate(raw_market):
        if not raw or not isinstance(raw, (list, tuple)) or len(raw) < 1:
            continue
        order = list(raw)
        op = order[0]
        item = order[1] if len(order) > 1 else None
        qty = int(order[2]) if len(order) > 2 else 1
        source = 'PUMP_ENTRY' if (op == 'BUY_PRODUCT' and item == 'WHEAT' and qty == st.get('requested_entry') and st.get('entry_step') == step) else 'ROUTE'
        raw_intents.append({
            'op': op,
            'item': item,
            'qty': qty,
            'raw_order': order,
            'slot_idx': slot_idx,
            'source': source,
        })

    # Reconcile persistent deferred sales with deadlines
    for d in st.get('deferred_sales', []):
        item = d['item']
        qty = d['qty']
        deadline = d.get('deadline', 0)
        avail = max(0, int(state_shed.get(item, 0)))
        actual_qty = min(qty, avail)
        if actual_qty > 0 and not any(i['op'] == 'SELL' and i['item'] == item for i in raw_intents):
            raw_intents.append({
                'op': 'SELL',
                'item': item,
                'qty': actual_qty,
                'raw_order': ['SELL', item, actual_qty],
                'slot_idx': 900,
                'source': 'DEFERRED',
                'deadline': deadline,
            })

    # 3. Exact Sequential Inventory Clamping for SELL intents
    sell_stock = dict(state_shed)
    valid_intents = []
    for intent in raw_intents:
        if intent['op'] == 'SELL':
            item = intent['item']
            req = intent['qty']
            if req <= 0:
                continue
            intent['liquidation'] = req >= 900
            avail = max(0, int(sell_stock.get(item, 0)))
            qty = min(req, avail)
            sell_stock[item] = avail - qty
            if qty > 0:
                intent['qty'] = qty
                intent['raw_order'][2] = qty
                valid_intents.append(intent)
        else:
            valid_intents.append(intent)

    # 4. Classify Intents into MUST, CRITICAL, OPTIONAL
    must_intents = []
    other_intents = []

    for intent in valid_intents:
        op = intent['op']
        item = intent['item']
        req = intent['qty']
        source = intent.get('source')
        is_must = False

        # Confirmed pump unwind
        if op == 'SELL' and item == 'WHEAT' and st['pending_unwind'] > 0:
            is_must = True
            intent['unwind'] = True
        # Survival feed: route BUY_PRODUCT WHEAT (NOT speculative pump entry!)
        elif op == 'BUY_PRODUCT' and item == 'WHEAT' and source == 'ROUTE':
            is_must = True
        # Route liquidation dump orders (req >= 900 or end of season)
        elif op == 'SELL' and (intent.get('liquidation') or step >= 710):
            is_must = True

        if is_must:
            intent['priority'] = PRIORITY_SURVIVAL if op == 'BUY_PRODUCT' else PRIORITY_CONFIRMED_PUMP_UNWIND
            intent['must_execute'] = True
            must_intents.append(intent)
        else:
            intent['must_execute'] = False
            other_intents.append(intent)

    # 5. Semantic-only merge of MUST_EXECUTE intents
    merged_must = []
    for intent in must_intents:
        merged = False
        for m in merged_must:
            if m['op'] == intent['op'] and m['item'] == intent['item']:
                m['qty'] += intent['qty']
                m['raw_order'][2] = m['qty']
                merged = True
                break
        if not merged:
            merged_must.append(intent)

    # Hard invariant assertion: NEVER truncate MUST_EXECUTE
    if len(merged_must) > 10:
        _SUB40C_REPORT['must_execute_overflow'] += 1
        # The raise below aborts this layer's market (the agent falls back to
        # the parent action), so every confirmed pump-unwind sell in the
        # batch loses its slot -- count them as evictions. This is the sub40c
        # counterpart of the legacy `_force_unwind` eviction counter.
        _SUB40C_REPORT['unwind_evictions'] += sum(
            1 for m in merged_must if m.get('unwind'))
        raise RuntimeError(f"MUST_EXECUTE exceeds market capacity: {len(merged_must)} > 10")

    _SUB40C_REPORT['must_execute_count'] += len(merged_must)

    # 6. Apply all MUST intents first to projected state
    selected = []
    for m in merged_must:
        selected.append({
            'order': list(m['raw_order']),
            'slot_idx': m['slot_idx'],
            'source': m.get('source'),
            'unwind': bool(m.get('unwind')),
        })
        if m['op'] == 'SELL' and m['item'] in state_market_inv:
            rev, new_i = _exact_sell_revenue(m['item'], state_market_inv[m['item']], m['qty'])
            state_market_inv[m['item']] = new_i
            state_bank += rev
            state_shed[m['item']] = max(0, state_shed.get(m['item'], 0) - m['qty'])
        elif m['op'] == 'BUY_PRODUCT' and m['item'] in state_market_inv:
            cost, new_i, filled = _exact_buy_fill(
                m['item'], state_market_inv[m['item']], m['qty'], max(0, state_bank),
                max(0, 100 - sum(state_shed.values())))
            state_bank -= cost
            state_market_inv[m['item']] = new_i
            state_shed[m['item']] = state_shed.get(m['item'], 0) + filled

    # 7. Stateful Marginal Candidate Selection Loop
    intent_pool = [dict(i) for i in other_intents]

    while len(selected) < 10 and intent_pool:
        best_candidate = None
        best_intent_idx = -1
        shed_count = sum(state_shed.values())

        for idx, intent in enumerate(intent_pool):
            op = intent['op']
            item = intent['item']
            qty = intent['qty']

            if op == 'SELL':
                avail = max(0, int(state_shed.get(item, 0)))
                if avail <= 0:
                    continue

                if item in _EQ_ITEMS:
                    # Marginal quantity optimization
                    q_star, marginal_val, v_exec = _search_best_marginal_quantity(
                        item=item,
                        available_qty=avail,
                        current_inv=state_market_inv[item],
                        step=step,
                        town_shops=town_shops,
                        st=st,
                        projected_cash=state_bank,
                        required_cash=required_cash,
                        projected_shed_count=shed_count,
                    )
                    if q_star > 0 and marginal_val > 0:
                        if best_candidate is None or marginal_val > best_candidate['value']:
                            best_candidate = {
                                'order': ['SELL', item, q_star],
                                'item': item,
                                'qty': q_star,
                                'value': marginal_val,
                                'is_critical': (shed_count > 85 or state_bank < required_cash),
                                'op': 'SELL',
                                'slot_idx': intent['slot_idx'],
                                'source': intent.get('source'),
                            }
                            best_intent_idx = idx
                else:
                    # Non-produce (FERTILIZER or route dumps): sell immediately at requested quantity
                    q_exec = min(qty, avail)
                    v_exec, _ = _exact_sell_revenue(item, state_market_inv[item], q_exec)
                    val = float(v_exec) + 200.0  # High priority route liquidity sale
                    if val > 0:
                        if best_candidate is None or val > best_candidate['value']:
                            best_candidate = {
                                'order': ['SELL', item, q_exec],
                                'item': item,
                                'qty': q_exec,
                                'value': val,
                                'is_critical': True,
                                'op': 'SELL',
                                'slot_idx': intent['slot_idx'],
                                'source': intent.get('source'),
                            }
                            best_intent_idx = idx

            else:
                # Buy intent (BUY_LAND, HIRE, BUY_ANIMAL, BUY_SEED, PUMP_ENTRY)
                cost = _exact_order_cost(intent['raw_order'], state_bank, state_quads, state_hires, state_market_inv, prices)
                val = 50.0 if state_bank >= cost else -10.0
                if val > 0:
                    if best_candidate is None or val > best_candidate['value']:
                        best_candidate = {
                            'order': list(intent['raw_order']),
                            'item': item,
                            'qty': qty,
                            'value': val,
                            'is_critical': False,
                            'op': op,
                            'slot_idx': intent['slot_idx'],
                            'source': intent.get('source'),
                        }
                        best_intent_idx = idx

        if best_candidate is None or best_candidate['value'] <= 0:
            break

        selected.append({
            'order': best_candidate['order'],
            'slot_idx': best_candidate['slot_idx'],
            'source': best_candidate.get('source'),
        })
        if best_candidate['is_critical']:
            _SUB40C_REPORT['critical_admitted'] += 1
        else:
            _SUB40C_REPORT['optional_admitted'] += 1

        # Update projected state
        op = best_candidate['op']
        item = best_candidate['item']
        qty = best_candidate['qty']
        if op == 'SELL':
            rev, new_i = _exact_sell_revenue(item, state_market_inv[item], qty)
            state_market_inv[item] = new_i
            state_bank += rev
            state_shed[item] = max(0, state_shed.get(item, 0) - qty)
        elif op == 'BUY_PRODUCT' and item in state_market_inv:
            spent, new_i, filled = _exact_buy_fill(
                item, state_market_inv[item], qty, max(0, state_bank),
                max(0, 100 - sum(state_shed.values())))
            state_bank -= spent
            state_market_inv[item] = new_i
            state_shed[item] = state_shed.get(item, 0) + filled
        elif op == 'BUY_ANIMAL':
            filled = min(qty, max(0, 100 - sum(state_shed.values())))
            state_bank -= _exact_order_cost(['BUY_ANIMAL', item, filled], state_bank,
                                            state_quads, state_hires, state_market_inv, prices)
            state_shed[item] = state_shed.get(item, 0) + filled
        else:
            cost = _exact_order_cost(best_candidate['order'], state_bank, state_quads, state_hires, state_market_inv, prices)
            state_bank -= cost
            if op == 'HIRE':
                state_hires += 1
            elif op == 'BUY_LAND':
                state_quads.append('EXTRA')

        # Remove or reduce intent from pool
        chosen_intent = intent_pool[best_intent_idx]
        if chosen_intent['op'] == 'SELL' and chosen_intent['qty'] > qty:
            chosen_intent['qty'] -= qty
            chosen_intent['raw_order'][2] = chosen_intent['qty']
        else:
            intent_pool.pop(best_intent_idx)

    # 8. Persistent Deferral: record remaining unselected produce sales with deadlines
    deferred = []
    next_peak_deadline = get_next_peak_step(step, strictly_future=False)
    # A leftover produce sale is critical under the same test the selection
    # loop applies to candidates (shed above cap or cash below required
    # liquidity), evaluated on the final projected state. The split mirrors
    # critical_admitted / optional_admitted so neither counter masks the other.
    critical = sum(state_shed.values()) > 85 or state_bank < required_cash
    for intent in intent_pool:
        if intent['op'] == 'SELL' and intent['item'] in _EQ_ITEMS:
            avail = max(0, int(state_shed.get(intent['item'], 0)))
            if avail > 0:
                deferred.append({
                    'item': intent['item'],
                    'qty': min(intent['qty'], avail),
                    'step': step,
                    'deadline': next_peak_deadline,
                })
                if critical:
                    _SUB40C_REPORT['critical_deferred'] += 1
                else:
                    _SUB40C_REPORT['optional_deferred'] += 1
    st['deferred_sales'] = deferred

    # Sort selected by original slot_idx to preserve market slot topology
    selected.sort(key=lambda x: x['slot_idx'])

    # Merge adjacent identical sells to conserve slots without changing semantics
    dense_orders = []
    for item in [x['order'] for x in selected]:
        if dense_orders and item and dense_orders[-1] and item[0] == 'SELL' and dense_orders[-1][0] == 'SELL' and len(item) >= 3 and len(dense_orders[-1]) >= 3 and item[1] == dense_orders[-1][1]:
            dense_orders[-1][2] = int(dense_orders[-1][2]) + int(item[2])
            _SUB40C_REPORT['merged_sales'] += 1
        else:
            dense_orders.append(list(item))

    # 9. Topologically order funding dependencies & prune infeasible purchases
    final_orders = _satisfy_funding_dependencies(
        selected=dense_orders,
        cash=cash,
        unlocked_quads=unlocked_quads,
        hires_today=hires_today,
        market_inv=market_inv,
        prices=prices,
        shed=projected_stock,
    )

    return final_orders[:10]


