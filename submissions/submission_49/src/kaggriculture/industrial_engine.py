"""Sub49 Industrial Engine: High-performance opportunistic labor & livestock allocator.

Core mechanisms:
1. Dynamic opportunistic board scanning for structure placement (no static cell hardcoding).
2. Proximity-ranked candidate structures around central shed.
3. Persistent structure reservations: (x, y) -> 'COOP' | 'PASTURE'.
4. Worker-Owner Registry:
   - 0..expected_native_hands are 'native'.
   - Confirmed extra workers are assigned to industrial animal care or field maintenance.
5. High-speed Manhattan distance pathing with collision mitigation.
"""

_SHED_TILES = ((4, 4), (5, 4), (4, 5), (5, 5))

# Ranked candidate structure cells sorted by Manhattan distance to shed tiles
# Covers 36 cells around the central shed across all quadrants
CANDIDATE_CELLS = [
    # Distance 1 from shed
    (4, 3), (5, 3), (3, 4), (6, 4), (3, 5), (6, 5), (4, 6), (5, 6),
    # Distance 2 from shed
    (4, 2), (5, 2), (3, 3), (6, 3), (2, 4), (7, 4), (2, 5), (7, 5), (3, 6), (6, 6), (4, 7), (5, 7),
    # Distance 3 from shed
    (4, 1), (5, 1), (3, 2), (6, 2), (2, 3), (7, 3), (1, 4), (8, 4), (1, 5), (8, 5), (2, 6), (7, 6), (3, 7), (6, 7), (4, 8), (5, 8)
]

BASE_PRICES = {
    'CARROT': 35, 'TOMATO': 60, 'STRAWBERRY': 120, 'MELON': 250,
    'EGG': 50, 'MILK': 160, 'WOOL': 200,
}


def dist(p1, p2):
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


def walk_toward(pos, target):
    fx, fy = pos
    tx, ty = target
    dx = tx - fx
    dy = ty - fy
    if abs(dx) > abs(dy):
        return ['EAST'] if dx > 0 else ['WEST']
    elif dy != 0:
        return ['SOUTH'] if dy > 0 else ['NORTH']
    return ['PASS']


def is_unlocked(x, y, unlocked_quads):
    q = 'NW' if x < 5 and y < 5 else ('NE' if x >= 5 and y < 5 else ('SW' if x < 5 and y >= 5 else 'SE'))
    return q in unlocked_quads


def scan_and_reserve_structures(state, tiles, unlocked_quads, day, unlocked_shops):
    """Opportunistically scans the board and reserves empty unlocked cells persistently."""
    coop_demand = sum(s in ('BAKERY', 'BRUNCH_SPOT', 'DINER') for s in unlocked_shops)
    target_coops = 4 if coop_demand >= 1 else 2
    target_pastures = 6

    current_coops = sum(1 for (x, y), st in state['reserved_structures'].items() if st == 'COOP')
    current_pastures = sum(1 for (x, y), st in state['reserved_structures'].items() if st == 'PASTURE')

    # Reserve coops
    if current_coops < target_coops:
        for cx, cy in CANDIDATE_CELLS:
            if current_coops >= target_coops:
                break
            if (cx, cy) not in state['reserved_structures'] and is_unlocked(cx, cy, unlocked_quads):
                if tiles[cy][cx] is None:
                    state['reserved_structures'][(cx, cy)] = 'COOP'
                    current_coops += 1

    # Reserve pastures
    if current_pastures < target_pastures and day >= 6:
        for cx, cy in CANDIDATE_CELLS:
            if current_pastures >= target_pastures:
                break
            if (cx, cy) not in state['reserved_structures'] and is_unlocked(cx, cy, unlocked_quads):
                if tiles[cy][cx] is None:
                    state['reserved_structures'][(cx, cy)] = 'PASTURE'
                    current_pastures += 1


def run_industrial_worker(actor, role, observation, state):
    """Executes chores strictly for confirmed industrial workers."""
    farm = observation['farms'][int(observation['player'])]
    private = observation['private']
    tiles = farm['tiles']
    shed = private.get('shed', {})
    inventories = private.get('inventories', [])

    hand_idx = actor - 1
    if hand_idx >= len(farm['hands']):
        return ['PASS']

    pos = tuple(farm['hands'][hand_idx])
    hand_inv = inventories[actor] if len(inventories) > actor else {}
    at_shed = pos in _SHED_TILES
    closest_shed = min(_SHED_TILES, key=lambda s: dist(pos, s))

    carried_goods = sum(hand_inv.get(k, 0) for k in ('EGG', 'MILK', 'WOOL', 'FERTILIZER', 'TOMATO', 'MELON', 'STRAWBERRY'))

    # 1. Unload produce at shed
    if carried_goods > 0 and at_shed:
        return ['DROP']
    if carried_goods >= 3:
        return walk_toward(pos, closest_shed)

    # 2. Place carried animals on reserved structures
    if hand_inv.get('GOOSE', 0) > 0:
        target = next(((rx, ry) for (rx, ry), st in state['reserved_structures'].items() if st == 'COOP' and isinstance(tiles[ry][rx], dict) and tiles[ry][rx].get('kind') == 'COOP' and not tiles[ry][rx].get('animal')), None)
        if target:
            return ['PLACE', 'GOOSE', 1] if pos == target else walk_toward(pos, target)
        return walk_toward(pos, closest_shed)

    if hand_inv.get('COW', 0) > 0 or hand_inv.get('SHEEP', 0) > 0:
        an = 'COW' if hand_inv.get('COW', 0) > 0 else 'SHEEP'
        target = next(((rx, ry) for (rx, ry), st in state['reserved_structures'].items() if st == 'PASTURE' and isinstance(tiles[ry][rx], dict) and tiles[ry][rx].get('kind') == 'PASTURE' and not tiles[ry][rx].get('animal')), None)
        if target:
            return ['PLACE', an, 1] if pos == target else walk_toward(pos, target)
        return walk_toward(pos, closest_shed)

    # 3. Pickup animal from shed if empty reserved structure exists
    if at_shed and shed.get('GOOSE', 0) > 0 and any(st == 'COOP' and isinstance(tiles[ry][rx], dict) and tiles[ry][rx].get('kind') == 'COOP' and not tiles[ry][rx].get('animal') for (rx, ry), st in state['reserved_structures'].items()):
        return ['PICKUP', 'GOOSE', 1]
    if at_shed and (shed.get('COW', 0) > 0 or shed.get('SHEEP', 0) > 0) and any(st == 'PASTURE' and isinstance(tiles[ry][rx], dict) and tiles[ry][rx].get('kind') == 'PASTURE' and not tiles[ry][rx].get('animal') for (rx, ry), st in state['reserved_structures'].items()):
        an = 'COW' if shed.get('COW', 0) > 0 else 'SHEEP'
        return ['PICKUP', an, 1]

    # 4. Build reserved structures
    unbuilt_target = None
    unbuilt_type = None
    unlocked_quads = set(farm.get('unlocked_quadrants', ['NW']))
    for (rx, ry), stype in state['reserved_structures'].items():
        if is_unlocked(rx, ry, unlocked_quads) and tiles[ry][rx] is None:
            unbuilt_target = (rx, ry)
            unbuilt_type = 'BUILD_' + stype
            break

    if unbuilt_target and dist(pos, unbuilt_target) <= 5:
        if pos == unbuilt_target:
            return [unbuilt_type]
        return walk_toward(pos, unbuilt_target)

    # 5. Animal Chores
    best_target = None
    best_action = None
    min_d = 999

    for r in range(10):
        for c in range(10):
            t = tiles[r][c]
            if isinstance(t, dict) and t.get('kind') in ('COOP', 'PASTURE') and t.get('animal'):
                d = dist(pos, (c, r))
                if not t.get('fed_today', False):
                    if d < min_d:
                        min_d = d
                        best_target = (c, r)
                        best_action = 'FEED'
                elif not t.get('cared_today', False) and best_action != 'FEED':
                    if d < min_d:
                        min_d = d
                        best_target = (c, r)
                        best_action = 'CARE'
                elif t.get('yield_units', 0) > 0 and best_action not in ('FEED', 'CARE'):
                    if d < min_d:
                        min_d = d
                        best_target = (c, r)
                        best_action = 'HARVEST'
                elif t.get('fertilizer_available', False) and best_action not in ('FEED', 'CARE', 'HARVEST'):
                    if d < min_d:
                        min_d = d
                        best_target = (c, r)
                        best_action = 'COLLECT_FERTILIZER'

    if best_target:
        if pos == best_target:
            if best_action == 'FEED':
                if hand_inv.get('WHEAT', 0) > 0:
                    return ['FEED']
                if at_shed and shed.get('WHEAT', 0) > 0:
                    return ['PICKUP', 'WHEAT', 3]
                if shed.get('WHEAT', 0) > 0:
                    return walk_toward(pos, closest_shed)
            else:
                return [best_action]
        else:
            if best_action == 'FEED' and hand_inv.get('WHEAT', 0) == 0:
                if at_shed and shed.get('WHEAT', 0) > 0:
                    return ['PICKUP', 'WHEAT', 3]
                if shed.get('WHEAT', 0) > 0:
                    return walk_toward(pos, closest_shed)
                return walk_toward(pos, best_target)
            return walk_toward(pos, best_target)

    # 6. Field & Crop Maintenance
    best_crop = None
    best_crop_act = None
    crop_d = 999
    for r in range(10):
        for c in range(10):
            t = tiles[r][c]
            if isinstance(t, dict) and t.get('kind') == 'PLANT':
                d = dist(pos, (c, r))
                if t.get('yield_units', 0) > 0 and d < crop_d:
                    crop_d = d
                    best_crop = (c, r)
                    best_crop_act = 'HARVEST'
                elif not t.get('watered_today', False) and best_crop_act != 'HARVEST' and d < crop_d:
                    crop_d = d
                    best_crop = (c, r)
                    best_crop_act = 'WATER'
    if best_crop and crop_d <= 5:
        return [best_crop_act] if pos == best_crop else walk_toward(pos, best_crop)

    return ['PASS']

