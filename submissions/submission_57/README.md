# Submission 57 (research): improving the labor plan inside the tape

Status: **nothing to ship.** Every lever tested loses margin or is null against sub 54 (nr4). Sub 54 remains the live submission.

## What the tape does with its labor

`tools/labor.py` hooks the engine's `_apply_unit_action` and classifies every unit-turn of both seats by effect. It also logs each premium lot from harvest to shed. Data: 4 worlds in `runs/labor1.jsonl`.

| days | unit-turns/day | ops | moves | PASS | no-op | moves/op |
|---|---|---|---|---|---|---|
| 0–5 | 119 | 0.39 | 0.38 | 0.22 | 0.01 | 0.97 |
| 6–10 | 212 | 0.46 | 0.45 | 0.08 | 0.01 | 0.97 |
| 11–19 | 254 | 0.53 | 0.42 | 0.04 | 0.01 | 0.80 |
| 20–29 | 275 | 0.52 | 0.43 | 0.05 | 0.00 | 0.82 |

- **Ops per day, days 20–29:** WATER 43, HARVEST 28, CARE 15, COLLECT_FERTILIZER 14, FEED 11–13, PLANT 9, FERTILIZE 8.
- **Units work to the end of the day.** In 169 of 242 unit-days the last active hour is 23, and the last op is usually a WATER.
- **Wasted walking is small.** Re-ordering each unit-day's own op stops, with no precedence constraints at all, would save about 11% of moves (12 per day from day 11; `tools/tspbound.py`). That is roughly one turn per unit-day.
- **Carrying:** milk averages 8 steps from harvest to shed and strawberry 9.4, and about half of both arrives only at the night drop.

## Levers tested

All results are paired against nr4 on identical games, n=64, seeds 9500001+: 8 seeds × {cha22, herd_safe, pop_robust, v57} × 2 seats.

### 1. Herd economics: refuted (`src/he_layer.py`)

- **Why it looked promising.** Wool falls to the $2 floor from day 10 in worlds without a yarn store. Even so, the tape buys 3–5 more sheep on days 8–9, and each one eats $40 of wheat a day.
- **What was tested.** Two things:
  - Skipping sheep or cow buys from day 6 while no shop demands the product.
  - Retiring floored animals by dropping FEED and CARE so they escape.

| variant | d own | d margin |
|---|---|---|
| he_s (skip sheep buys) | +$37 | **−$3,202 ± 465** |
| he_c (skip cow buys) | +$758 | −$1,081 ± 201 |
| he_sc (both) | +$517 | −$4,639 ± 570 |
| he_rs (retire sheep at ≤ $10) | −$1,585 | −$4,922 ± 809 |
| he_rc (retire cows at ≤ $30) | −$42 | −$489 ± 163 |

- **Result.** Even in no-yarn worlds, he_s gains us $484 of our own money but costs $1,448 of margin.
- **Cause.** Our floor-price surplus is what holds the mirror rival's book down. This is the mirror-supply externality again.

### 2. Delivery at shed passes: refuted (`src/sp_layer.py`)

**Upper bound, from an engine patch** (`tools/oracle_shed.py`, 6 seeds × 4 lineages × 2 seats, n=48):

| patch | margin vs base |
|---|---|
| o1: every harvest goes straight to the shed | +$5,193 ± 367 (own +$229) |
| o3: free PLACE when the unit already stands on a shed tile | **+$548 ± 64** |
| o4: o3, plus units 1 step from the shed | +$2,042 ± 232 (really costs 2–3 turns per event) |

**The real layer.** The unit PLACEs its premium goods when it is on a shed tile, which costs 1 turn. Its later commands are queued, and the lag is absorbed by skipping queued PASSes and certain no-ops (chassis `_is_noop`). Moves are never skipped.

| variant | d margin | notes |
|---|---|---|
| sp_s (only while the tape has a spare PASS) | −$52 ± 57 | about 4 events per game |
| sp_c1 (1 event per unit-day, unabsorbed lag drops the day's last command) | −$874 ± 129 | |
| sp_c2 (2 events per unit-day) | −$872 ± 122 | |
| sp_c1m (sp_c1 without eggs) | −$742 ± 141 | |

This is the third delivery layer refuted on this tape, after dd (+$105 ± 85) and the courier hand (−$0.1k to −$1.8k). No free turn exists, and a lost end-of-day WATER or FEED costs more than the delivery gains.

### 3. Route choice: not run

- **What routes vary.** After day 6 all 41 tapes plant the same crops: about 138 wheat, 29 strawberry and 29 carrot seeds. Route 12 is the exception, with 40 strawberries.
- **Why that rules it out.** The tapes differ only in the goose/sheep/cow mix, and herd swaps are already measured as margin-negative: hd2_force −$1.1k, cs_free −$1.6k.

## Conclusion

The tape is at a local optimum for margin in mirror play:

- Its labor is saturated, and its walking is within about 11% of re-ordered optimal.
- Every production or supply cut helps the rival more than us.
- Delivery value needs turns the tape does not have.

The remaining +$5k of delivery value (o1), and the top teams' own-production edge, can only come from a different plan. That means a new tape or a closed-loop planner, with harvest drop-offs designed in and a farm layout where premium sources sit next to the shed. It cannot come from a layer on this tape.

## Feasibility check: can the tape's own day deliver as it goes? (no)

**Question.** A delivery-first plan needs premium harvests to reach the shed early without dropping any of the tape's work. Is there room for that inside our layout and labor budget?

**How it was tested** (`tools/dayprobe.py`, OR-Tools CP-SAT 9.15). Each logged day, days 11–28, gets the tape's exact effective ops: same units, same start hours and tiles, 24 turns, each op 1 turn, Manhattan walking. The solver re-sequences each unit's day to minimize premium arrival (milk, wool, strawberry). Conservative rules keep the answer a real schedule:
- ops on the same tile keep their order;
- consuming ops stay after the op that supplied them;
- wheat and fertilizer drop-offs only move earlier, and pickups only move later;
- plant harvests only move earlier.

Hands spawn on whichever shed tile is least crowded, so everything before the last hire of the day (hour 1–2) is frozen. Planning each hand from the farthest shed tile, or with even one extra turn, makes every day infeasible: the tape has no slack at the hand starts. The tape's own schedule passes the model in every day tested ("check" mode).

**Arrival times.** Instant delivery (the o1 bound) would bring premium goods to the shed at the harvest hour, 9.7 on average.

| 72 days (4 games) | mean premium arrival hour | units at the shed before hour 22 |
|---|---|---|
| tape | 18.96 | 1,003 / 2,159 |
| re-sequenced | 18.53 | 1,013 |
| re-sequenced + optional 1-turn shed PLACE stops | 18.21 | 1,063 |

- On 288 more days (16 games), arrival moves from 19.09 to 18.77.
- With 180 s and 12 cores per day, the solver's own lower bound still allows only about 2 h earlier on hard days (e.g. 21.0 → 18.9).

**Dollars** (`tools/schedreplay.py`: same seed and opponent, our agent still sets market orders and hires, units follow the schedule).
- The baseline replay matches the logged game to the dollar.
- All schedule replays keep the same shop draws (same world) and finish every job; 0–45 ops per game turn into no-ops.
- Re-sequenced vs base, paired: margin −$5 ± 123 over 8 distinct games (16 rows, seat-swapped copies identical), and −$470 ± 488 over the other 4. That is null.

**Answer.** Our layout, units and turn budget leave room to move premium arrival by under half an hour on average, and at most about 2 hours on hard days. That is worth nothing measurable, against the +$5.2k of instant delivery. The delivery value can't come from scheduling the current tape better. It needs a different farm: premium sources placed on the units' shed paths, or a different labor budget.

## Tools

| tool | what it does |
|---|---|
| `tools/labor.py`, `tools/labor_report.py` | exact unit-turn classification and premium carry log of local games |
| `tools/tspbound.py` | re-ordering bound on each unit-day's walking |
| `tools/oracle_shed.py` | oracle_delivery plus the o3/o4 shed-pass patches |
| `tools/split.py` | paired deltas split by shop world (yarn, milk shop count) |
| `tools/dayprobe.py` | CP-SAT re-sequencing of the tape's own day (check / reorder / place modes); saves schedules |
| `tools/schedreplay.py` | replays a logged game with our units following the solved schedules; parity-checked base |
| `tools/build.py` | builds `build/<name>/main.py` = nr4 + sub 57 layers; builds were deleted and can be rebuilt |
