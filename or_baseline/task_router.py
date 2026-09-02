"""
Task Router: Spatial Task Clustering, Multi-Agent Dispatching, and Local Action Execution.
"""

from typing import Dict, List, Tuple, Any, Optional, Set
from .config import BOARD_SIZE, CROPS, SHED_ACCESS_TILES

class TaskRouter:
    def __init__(self):
        # Persistent target assignment per worker: worker_idx -> (target_x, target_y)
        self.worker_targets: Dict[int, Optional[Tuple[int, int]]] = {}
        self.current_day: int = -1

    def _reset_if_new_day(self, day: int):
        if day != self.current_day:
            self.current_day = day
            self.worker_targets.clear()

    def get_pending_tasks(
        self,
        tiles: List[List[Any]],
        day: int,
        planned_crop: Optional[str],
        available_seeds: int,
    ) -> List[Tuple[int, int, str, int]]:
        """
        Scans all tiles and returns list of (x, y, action_type, priority).
        Lower priority number = higher urgency.
        1: HARVEST ready crops (frees tile, secures yield)
        2: WATER unwatered plants (survival & yield bonus)
        3: DIG weeds
        4: PLANT new seeds on empty tiles
        """
        tasks: List[Tuple[int, int, str, int]] = []
        plantable_seeds = available_seeds

        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                tile = tiles[y][x]
                if tile == "LOCKED":
                    continue

                if tile is None:
                    # Empty unlocked tile
                    if planned_crop and plantable_seeds > 0 and day < 27:
                        tasks.append((x, y, "PLANT", 4))
                        plantable_seeds -= 1
                    continue

                if isinstance(tile, dict):
                    kind = tile.get("kind")
                    if kind == "WEED":
                        tasks.append((x, y, "DIG", 3))
                        continue

                    if kind == "PLANT":
                        crop = tile.get("crop")
                        crop_data = CROPS.get(crop, {})
                        age = day - tile.get("planted_day", 0)
                        yield_units = tile.get("yield_units", 0)
                        ongoing = crop_data.get("ongoing", False)

                        # Check harvest condition
                        should_harvest = False
                        if not ongoing:
                            # One-time crop
                            # Wheat (age >= 4), Carrot (age >= 3), Melon (age >= 10, hit cap 6)
                            if crop == "MELON" and age >= 10 and yield_units >= 6:
                                should_harvest = True
                            elif crop != "MELON" and age >= crop_data.get("max_yield_day", 4):
                                should_harvest = True
                            elif day >= 28 and age >= crop_data.get("first_yield_day", 2) and yield_units > 0:
                                # End of season liquidation
                                should_harvest = True
                        else:
                            # Ongoing crop
                            if age >= crop_data.get("first_yield_day", 8) and yield_units > 0:
                                should_harvest = True

                        if should_harvest:
                            tasks.append((x, y, "HARVEST", 1))
                            continue

                        # Check watering condition
                        if not tile.get("watered_today", False):
                            tasks.append((x, y, "WATER", 2))
                            continue

        # Sort tasks by priority (urgency first)
        tasks.sort(key=lambda t: t[3])
        return tasks

    def plan_unit_actions(
        self,
        farmer_pos: List[int],
        hands_pos: List[List[int]],
        tiles: List[List[Any]],
        day: int,
        planned_crop: Optional[str],
        seeds: Dict[str, int],
    ) -> Tuple[List[str], List[List[str]]]:
        """
        Plans actions for Farmer and all Hands for the current turn.
        Returns (farmer_action, [hand_action_1, hand_action_2, ...]).
        """
        self._reset_if_new_day(day)
        
        num_hands = len(hands_pos)
        total_workers = 1 + num_hands
        all_positions = [farmer_pos] + hands_pos

        available_seeds = seeds.get(planned_crop, 0) if planned_crop else 0
        pending_tasks = self.get_pending_tasks(tiles, day, planned_crop, available_seeds)
        
        # Build task map: (x, y) -> action_type
        task_map: Dict[Tuple[int, int], str] = {(t[0], t[1]): t[2] for t in pending_tasks}
        
        # Keep track of tiles targeted by workers
        claimed_targets: Set[Tuple[int, int]] = set()

        actions: List[List[str]] = [["PASS"] for _ in range(total_workers)]

        # Step 1: Handle workers already standing on a task tile
        for w_idx, pos in enumerate(all_positions):
            p_tuple = (pos[0], pos[1])
            if p_tuple in task_map:
                act = task_map[p_tuple]
                if act == "PLANT":
                    actions[w_idx] = ["PLANT", planned_crop]
                else:
                    actions[w_idx] = [act]
                
                # Tile action executed this turn, remove from pending
                del task_map[p_tuple]
                self.worker_targets[w_idx] = None
                claimed_targets.add(p_tuple)

        # Step 2: For workers without immediate action, navigate to nearest unclaimed task
        for w_idx, pos in enumerate(all_positions):
            if actions[w_idx] != ["PASS"]:
                continue

            cur_pos = (pos[0], pos[1])
            target = self.worker_targets.get(w_idx)

            # Check if current target is still valid and uncompleted
            if target is not None and target in task_map:
                # Retain current target
                claimed_targets.add(target)
            else:
                # Find closest unclaimed task
                best_target = None
                best_dist = 999999
                
                # Prefer tasks by priority first, then distance
                for (tx, ty), act in task_map.items():
                    if (tx, ty) in claimed_targets:
                        continue
                    dist = abs(cur_pos[0] - tx) + abs(cur_pos[1] - ty)
                    if dist < best_dist:
                        best_dist = dist
                        best_target = (tx, ty)

                target = best_target
                self.worker_targets[w_idx] = target
                if target is not None:
                    claimed_targets.add(target)

            # Move towards target if assigned
            if target is not None:
                tx, ty = target
                dx = tx - cur_pos[0]
                dy = ty - cur_pos[1]

                if dx > 0:
                    actions[w_idx] = ["EAST"]
                elif dx < 0:
                    actions[w_idx] = ["WEST"]
                elif dy > 0:
                    actions[w_idx] = ["SOUTH"]
                elif dy < 0:
                    actions[w_idx] = ["NORTH"]
            else:
                # No tasks remain: move towards nearest shed access tile to drop off / assemble
                shed_dists = [(abs(cur_pos[0] - sx) + abs(cur_pos[1] - sy), (sx, sy)) for (sx, sy) in SHED_ACCESS_TILES]
                shed_dists.sort()
                best_shed = shed_dists[0][1]
                sx, sy = best_shed
                dx = sx - cur_pos[0]
                dy = sy - cur_pos[1]
                
                if dx > 0:
                    actions[w_idx] = ["EAST"]
                elif dx < 0:
                    actions[w_idx] = ["WEST"]
                elif dy > 0:
                    actions[w_idx] = ["SOUTH"]
                elif dy < 0:
                    actions[w_idx] = ["NORTH"]
                else:
                    actions[w_idx] = ["PASS"]

        farmer_action = actions[0]
        hands_actions = actions[1:]
        return farmer_action, hands_actions

