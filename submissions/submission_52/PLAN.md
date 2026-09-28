# Sub 52: a from-scratch farm plan and a closed-loop agent

Sub 52 does not reuse sub 50's recorded route or its layers. It builds a new farm plan from the game's economics and a new agent that carries the plan out closed-loop.

## 1. What limits a season

These findings are measured, not assumed; the tools are in `scratch/sub52/`.

- **Market model.** Price is set by inventory: I0 minus town consumption plus both players' sales, run through the engine's price curves. A sale at $1 is paid but does not add inventory.
  - `season.py` implements this.
  - On a replayed real game it reproduces the observed daily prices exactly for carrot, tomato, strawberry, melon and eggs.
- **Town demand is fixed by the shop draws.** Expected demand per season:

  | Product | Units | Product | Units |
  |---|---|---|---|
  | Wheat | 525 | Milk | 327 |
  | Strawberry | 426 | Tomato | 228 |
  | Carrot | 327 | Egg | 228 |
  | Wool | 228 | Melon | 30 (town center only) |

- **Market saturation against the field's supply** (`season.py`, rival = herd_safe):
  - Strawberry falls below ~$136 per extra unit past ~150 of our units. The V38 field sells about 250 each.
  - Milk falls below ~$100 per extra unit past ~100 units. The field sells about 240.
  - Wool saturates around 100-150 units.
  - Eggs, tomato, carrot and wheat are elastic: $35-70 per extra unit even at 200-400 units.
  - **So the standard V38 plan floods strawberry and milk and leaves eggs and tomato almost unsupplied.**
- **Labor.** The n-th hire of the day costs fib(n); even the 13th costs about $10 per turn. Labor is cheap next to what a turn earns ($30-80). What binds is tiles, early cash, and the market for each product.

## 2. The target farm

**Current estimate (supersedes the table below).** After calibrating to the executor (§6), the plan edge is **+$5-8k**: the optimized plans score $78-81k against $73k for sub 50's plan at the same labor efficiency. The routing planner (§7) has since raised labor efficiency, but only on the small fidelity farm. The full-farm projection has not been re-measured, so the numbers below are not restored yet.

**Historical (pre-calibration, cheap-labor model).** Found by `optimize.py` (hill-climbing over a day-by-day simulator in `planner.py`) and re-scored by `inspect_plan.py` on 24 fresh shop worlds:

| | Sub 50 (model) | New plan (4 runs agree) |
|---|---|---|
| Land | NE day 6, SW day 11 | **NE day 4-6, SW day 6-8** (DSM: day 6 / 9) |
| Melons, day 0 | 12 | 12-14 (same) |
| Geese | 1 | **8-9, from days 0-6** |
| Cows / sheep | 8 / 8 | 5-8 / 8-12 |
| Strawberry plantings | 33 (20 by day 8, then 13 on day 11) | **17-27, spread over days 3-13** |
| Tomato plantings | 0 | **17-28, spread over days 4-18, fertilized** |
| Carrot share of wheat/carrot tiles | 0 | 10-20% |
| Hands per day | 10-13 | 11-14 |
| **Model money vs herd_safe supply** | **$97.5k** | **$116-117k (+$19k)** |
| **Model money vs DSM supply** | **$107k** | **$119-124k (+$12-17k)** |

Where the gain comes from (model): eggs +$12-16k, tomato +$10-14k, strawberry sold into an unflooded market, and more fertilizer. Less of it goes to wheat and milk.

The optimizer independently arrived at several of DSM's features: early land, 5+ geese, tomato spread over days 9-18, and fewer strawberries sold at a higher price. DSM is the ladder's #1 team.

**Caveats.** The simulator scores sub 50's own plan about 20% optimistic, and the error runs in the same direction for every plan. The rival profile is fixed and does not react. The labor model has not been checked against real walking. Every claim above is checked in real games in steps 4-5 below.

## 3. The agent: closed-loop, no tape

Recorded tapes break outside the game they were recorded in: the DSM clone makes $75k vs $115k. So the new agent recomputes its actions every turn.

1. **Plan table (offline).** The plan is split at step 144, when the first two shops are known:
   - **Days 0-5 are one shared opening** used by every plan: day-0 melons, the first animals, and land bought before day 6. By step 144 those decisions are already made, so the table cannot vary them.
   - **Continuations from day 6 are optimized per ordered shop pair (64).** Order matters because the first shop consumes from day 3 and the second from day 6, so a reversed pair gives a different day-6 market.
   - Each continuation is optimized starting from the day-6 state that the shared opening actually produces (money, tiles, animals, stock), not from day 0.
2. **Daily scheduler (online, every day at hour 0).**
   - Turn today's plan items into tasks with deadlines: feed, care, collect fertilizer, harvest at the held cap, water on the required days, fertilize at the exact ages, plant, build, place, and pick up wheat and fertilizer.
   - Size the hire count to the task load (the marginal-cost rule from §1).
   - Assign tasks to units as nearest-neighbour tours starting from the shed spawn tiles.
   - Re-plan when state diverges: weeds, failed buys, cash.
3. **Market controller (every turn).**
   - Sell using the same marginal-price allocation as the simulator, fed by observed inventory, known town consumption, and the rival's held stock (visible on their tiles).
   - Buy feed wheat as needed.
   - Run a wheat wash in the opening and the step%4 wheat pump (a known ~+$1k per game).
4. **Opening (days 0-5).** A cash-exact script for melons, the first geese and sheep, wheat, and the wheat wash, checked against the $1,034 hire threshold from `opening-starvation`.

## 4. Build order, with a pass/fail gate after each step

| Step | Deliverable | Gate |
|---|---|---|
| 1 | Scheduler and executor running a small fixed plan (melons + wheat + 6 geese) | Realized output and hire count within 10% of `planner.py`'s prediction, over 10 local games. **Done (§6-7).** |
| 2 | **Cash feasibility and the opening.** The planner checks affordability at purchase time: morning buys come before that day's sales, the cash floor is $0, and the optimizer gets no −$2,500 allowance. The executor forecasts cash from scheduled income instead of holding a flat reserve. A cash-exact days 0-5 opening that includes the wheat wash. | The executor completes every day-0 to day-5 purchase of the plan on 10 seeds; money never falls below the hire threshold ($1,034 at step 25) |
| 3 | Full executor on a cash-feasible plan (first sub 50's plan for parity, then the optimized plan) | Realized money ≥ 85% of the model's; no escapes, no weed losses |
| 4 | Market controller and wheat pump | Paired margin vs sub 50 ≥ 0 on the development gauntlet (below) |
| 5 | Plan table: shared opening + 64 ordered-pair continuations | The promotion test (below) |
| 6 | Ship | Submit only on the user's go |

**Kill rule:** applies to step 3, and only once step 2 has passed, so that the executor is never judged on a plan it could not afford. If step 3 stays below sub 50's realized money by more than $5k after two rounds of fixes, stop. That would mean the labor efficiency of a hand-optimized tape can't be matched closed-loop.

**Development gauntlet:** 6 public opponents × 10 seeds × 2 seats, `paired.py`. Every candidate change is tuned only on this set.

**Promotion test (step 5 and ship):**
- **Seeds:** a holdout set disjoint from the development seeds, fixed before step 4 starts and never used for tuning.
- **Pairing:** the candidate and sub 50 play the same opponent, seed and seat in every cell.
- **Coverage:** every cell completes. `paired.py` skips records with errors, so coverage and runtime errors are counted separately. Any error or timeout fails the test.
- **Pass:** the lower 95% confidence bound of the mean paired margin is > 0. No single opponent has a mean paired margin below −$2k. Wins exceed sub 50's on the same cells.

## 5. Biggest risks

- **Labor efficiency.** Tapes squeeze walking hard: every-other-day watering, 2-3 day wheat cycles. Step 1 measures this first, before anything else is built.
- **The egg market.** The plan leans on eggs. If the field adds geese, eggs lose their edge. Egg price curves are log-shaped (elastic), so the downside is small, and the plan table can cap geese.
- **Execution time per step.** The scheduler has to stay well under the per-step budget, so the plan search stays offline.

## 6. Step 1 status (2026-09-24)

**Executor:** `src/farm.py`, about 600 lines, no tape. Its parts:
- A per-tile care engine: watering only when a plant would die or earn a bonus, fertilizing at the ages that pay, harvesting at the right age or before the held cap, and harvest smoothing so wheat cycles de-synchronise.
- Routing: next-executable-operation logic, urgency priority, and serpentine sweep segments.
- A cash-budgeted morning manager and pace-based hiring.

It runs the fidelity plan (12 melons, 6 geese, wheat filler, NE land) with 0 errors, no escapes and about 0-1 weeds a day. The harness is `scratch/sub52/{run1,trace1,gate1}.py`.

**Gate 1 (10 seeds vs herd_safe):**
- Money is within 5% of the planner on every seed (mean ratio 1.05).
- The components only matched after recalibrating the planner:
  - Wheat and carrot fillers are not fertilized: our own wheat supply pushes the wheat price to about $26, so fertilizer doesn't pay.
  - Walking is 1.25 moves per operation, not 0.35.

**Labor efficiency is the open problem:**

| | Ops per unit-turn | Moves per op | Idle turns per day |
|---|---|---|---|
| Sub 50 tape | 0.57 | 0.75 | ~8 |
| Our executor | 0.35-0.45 | 1.0-1.5 | 20-50 |

Things tried:
- Greedy nearest-first routing.
- Angular zones: worse.
- Serpentine segments: about equal to greedy.
- Hire sizing: tight sizing leaves geese unfed; loose sizing inflates walking.

**What that means (calibrated planner, 24 worlds, rival herd_safe):**
- Sub 50's plan executed at our labor efficiency: $73k, against the $89-92k that sub 50's tape actually earns.
- The earlier optimized plans: $78-81k.
- The plan edge (+$5-8k) is smaller than the executor's labor handicap against the tape ($16-19k).

**Next:** a real daily routing optimizer. Build each unit's tour in the morning, with pickups batched at spawn, fewer and longer tours, and 2-opt tour improvement. Target at least 0.55 ops per unit-turn on the fidelity plan. Then re-optimize the plan with the planner calibrated to the executor.

## 7. Routing planner (2026-09-24)

`src/routing.py` treats each day as a vehicle routing problem (the same problem class that parcel-delivery route planning solves):
- **Vehicles:** units, each with a start tile, first acting turn, inventory, and a shift ending at turn 23.
- **Stops:** tiles with service time = number of ops, and needs (wheat for FEED, fertilizer, animals to place).
- **Supplies:** a route that needs supplies it isn't carrying starts with a detour to the shed.
- **Search:**
  - Construction by regret-2 insertion.
  - Local search with 2-opt, or-opt (segments of 1-3), inter-route relocate and swap.
  - Bounded by 60k cost evaluations, so results are deterministic; wall time is only a safety cap (about 0.23 s locally).
- **Fleet size:** the smallest fleet whose routes fit their shifts. If even the largest fleet doesn't fit, the lowest-value stops are dropped.

**In `farm.py`:**
- Plans at hour 0 and re-plans at hours 1-2 with actual unit positions.
- Hires follow the plan's fleet size.
- Units load supplies at the shed and then follow their routes.
- Jobs that appear mid-day go into the cheapest route.
- A unit that finishes its route steals the nearest stop from the most loaded route.
- Deadly stops go first after hour 15.
- Plantings are capped at the seeds on hand plus this morning's planned purchases, so there is no hiring for impossible work.
- The cash reserve covers 2 days of labor and feed.

**Fidelity plan, 3-10 seeds:**
- Money is $37-40k, up from $35-36k with greedy routing.
- Units per day dropped from 12-13 to 7-9.
- Efficiency is 0.49-0.51 ops per unit-turn, with 0.70-0.90 moves per op (the tape: 0.57 and 0.75). What remains is whole-unit rounding slack at this small farm size.

**Parity test (sub 50's farm plan on our executor):** blocked by early cash, not by labor.
- Sub 50's day-0 purchases (2 cows, 2 sheep, 12 melons) are not affordable from $3,000 without its opening cash engine (wheat washes, early sales).
- With a reserve, our agent defers melons and land and stays starved until day 14: $23k vs herd_safe's $94k.

**Next blocker:** days 0-10 cash flow. We need:
- A cash-flow forecast (income from melons on day 10, wool from day 6, milk from day 8) in place of the flat reserve.
- A cash-exact opening that includes the wheat wash (`opening-starvation` memory: the step-1/2 washes decide whether the step-25 hires land).

## 8. Step 2: cash-flow forecast (2026-09-24)

**How sub 50 pays for its opening** (`scratch/sub52/opening.py sub50 herd_safe 5200001`):
- Day 0 spends down to $12: 5 hires ($12), 2 cows and 2 sheep ($1,800), 12 melons ($960), wheat seed and feed.
- Days 1-5 run on fertilizer: about 4 units a day at about $95, collected in the morning, put in the shed and sold the same day. That pays for feed and the cows on days 2-3.
- Wool arrives on day 6, milk on day 8, melons on day 10 (+$14k).
- The wheat buy-and-resell nets about $0 per round; it is not a funding source.

**What changed in `farm.py`:**
- `forecast()` replaces the flat 2-day reserve. It holds back the worst cumulative shortfall over the next 3 days: labor (today's hire count), plus feed bought after our wheat stock and our own wheat harvests are used, against expected sales (`income_on`):
  - fertilizer from 2 days after an animal is placed, less what our own crops will use;
  - animal products and ongoing-crop output from the night before last;
  - one-time crop harvests the day after;
  - all at 80% of today's price.
  - It always keeps at least one day of labor and feed.
- Buys follow the plan's event order (land, animals, planned seeds), then fertilizer, then filler seed. Buying runs every hour, not just at hour 0.
- Animals are bought only for events already due (a bug had bought day-3 cows on day 0). Land counts as bought only once the quadrant is actually unlocked, so a failed purchase is retried.
- Before day 11, animal products are collected at once rather than held to the tile's cap. A unit at the shed puts sellable goods in immediately, except inputs its own route still needs. (Without that exception, a fertilizer pick-up/put-back loop killed the melons.)
- The hire cash margin is $2 instead of $30; the forecast already holds back the feed.

**Gate (`scratch/sub52/gate2.py`, sub 50's plan, 10 seeds vs herd_safe):**

| | Before (flat reserve) | After |
|---|---|---|
| Day-0 melons / cows | 3 / 3 (the cows included future ones) | 12 / 2, all seeds |
| Other day 0-5 items | days 7-11 | 1-2 days late; the second sheep comes on day 7-8 |
| Escaped animals | — | 0 on 9 seeds, 1-2 on one |
| Hires blocked by cash | — | 0 |
| Final money | $23k (1 seed) | **$35-37k** (sub 50 on the same seeds: $111k) |

- The small test plan is unchanged: $37.6k, with every opening item on time.
- Spending down to $45 on day 0, as sub 50 does, lost all four animals. Hires failed, so fertilizer never came in. The forecast now keeps one day of feed, which costs the second day-0 sheep. Selling fertilizer the same day in the forecast made no difference.

**Verdict:** the opening is no longer the blocker. By day 11 money is similar to sub 50's in scale (our melons yield 6 per plant, as sub 50's do). The $75k gap opens after day 11:
- money stays at $3-7k until day 20 (sub 50 has $17k by day 11);
- 1.1-1.7 moves per op on the larger farm (on the fidelity farm: 0.7-0.9);
- only 16 of the 33 planned strawberry plantings;
- weeds and a steady 2-6 empty tiles.

**Next:** step 3 (full executor) diagnosis. Find where the day 11-29 labor and planting go wrong on sub 50's plan: routes across 3 quadrants, strawberry seeding, and the harvest and sale pipeline.

## 9. Top adaptive teams as the reference (2026-09-25)

The public tape lineage (v9/4, ~1,500 Elo now) is deprecated. Nine of the eleven top teams don't replay any tape: their unit actions agree with our best route only at chance level (8-28%, `submission_53/tools/tape_match.py`). So the reference is their replays.

**Labor yardstick, days 11-27** (`tools/replay_labor.py`):

| | ops/unit-turn | moves/op | idle/day | units/day |
|---|---|---|---|---|
| DSM (#1) | 0.60 | 0.66 | 0.8 | 12.1 |
| Vadim / Azat / Arda | 0.57-0.58 | 0.72-0.76 | ~1 | 12 |
| tape lineage | 0.53-0.56 | 0.74-0.78 | 9-14 | 11-12 |

**Reference-plan test** (`tools/refplan.py`): DSM's executed plan is pulled from its replay (`tapeplan.plan_from_steps`) and run on farm.py, on the replay's seed with its exact shop sequence and cha22 as the rival.
- farm.py fulfils the plan completely: the same animals and premium plantings.
- Money: $78k mean against DSM's $116k (4 games).

Where the gap comes from, in order:
1. **Early cash.**
   - By day 8 DSM has sold 43 fertilizer (vs our 14), and it sells wool and milk the same day it gathers them.
   - That funds NE on day 5 and SW on day 8; we buy them on days 6-7 and 10-11.
   - It also places the herd on time. Ours was up to 8 days late, leaving empty pastures and coops (32-63 tile-days) and strawberries up to 5 days late.
2. **Wheat.** DSM gathers 670-820 and nets +$9-15k; we gather 280-460 and net -$2k to -$6k (feed buys). The cause is fewer wheat tile-days (290 vs 500): late land, empty tiles, idle housing.
3. **Animals unfed on production nights.** From day 12, 8-11 of 12 cows and sheep are fed. Routes run out of day with the unit next to the animal. On one game that lost about 87 milk and 69 wool against the care ceiling.
4. **Melon race.** Same 60 melons; DSM sells 36 on day 10, we sell 6 (the rest ride in unit pockets until midnight): -$3k to -$4.6k.
5. **Crew organisation.** DSM units do 13.6 ops and 9.2 moves a day, on 6.2 neighbouring tiles (1.5 moves per tile, 83% in one quadrant). Ours do 10.7 ops and 11.8 moves on 4.5 scattered tiles. DSM waters every crop tile daily (48 WATER/day vs our 28), so its stops are contiguous sweeps.

Diagnostic tools: `emptydiag.py`, `animaldiag.py`, `cashflow.py`, `unitstats.py`. A/B harness: `abrun.sh` + `absummary.py`.

**Switches added to farm.py (environment overrides, defaults are the old behaviour).** Mean money on DSM's 4 games:

| switch | result |
|---|---|
| `SUB52_WATER_ALL=1` | eff 0.48 → 0.52-0.54, moves/op 1.05 → 0.85-0.9; money flat |
| `SUB52_FILL_RESERVED=1 SUB52_RESERVE_LEAD=5` | reserved tiles grow wheat until their event: +$0.9k |
| `SUB52_SHIFT_END` 20-22, `SUB52_FEED_HOUR` 10 | worse (more hires, more walking) |
| `SUB52_BUILD_LEAD` 0-1 | no gain |
| `SUB52_COURIER=800 SUB52_FERT_SELL_UNTIL=13` | best so far, $81.7k (+$2.7k). COURIER=400 costs $8k in walking |

Running total: $78.2k → $81.7k, still $35k behind DSM on its own plan.

**Next.** A 4-game panel is too small. First widen it to other teams' plans (Vadim, Arda, Azat, Mother-Goose) so fixes don't overfit DSM. Then:
- an opening cash engine that funds land on days 5 and 8 on time;
- same-day melon harvest and sale on day 10;
- feed-first routing on production nights;
- zone sweeps for the crew.

### 9.1 Wider panel and the opening (2026-09-25, later)

**Panel.** `abrun.sh` now takes `PANEL=team,team,...` (4 games each). The standing panel is 24 games: DSM, Majkel1337 (mean $125k in replays/top), Arda, Azat, Vadim, Mother-Goose. `absummary.py` reports per team, plus the overall ratio of our money to the team's own.

| config | panel mean | ratio |
|---|---|---|
| base (defaults) | $84.0k | 0.760 |
| best of §9 (COURIER 800, FERT_SELL_UNTIL 13, WATER_ALL, FILL_RESERVED, RESERVE_LEAD 5) | $85.2k | 0.770 |
| + opening fixes below (`popen`) | $86.4k | 0.782 |

Paired, `popen` beats best by +$1,230 ± 715 per game (16/23 wins) and base by +$2,603 ± 1,336. On the wider panel, §9's best switches are worth only about +$1.1k; they helped DSM and hurt Mother-Goose.

**The top-team opening** (`tools/opening.py`, replay-only; DSM and Majkel agree):
- **Day 0:** 5 animals (3 sheep, 2-3 cows, about $2.4k), 6-12 melon seeds, wheat. 5 units, 4 hires for $7. They end the day at $2-23.
- **Days 1-5:** 4-5 fertilizer sold every day (about $400-500 a day) pays for the strawberry seeds.
- **Day 6:** wool ($3.2-3.6k) pays for NE at hour 5 and 4 more cows.
- **Day 8:** milk ($2.3-3.3k) pays for SW on day 8 or 9.
- **Day 10:** the melons sell.

**Our day 0** (`tools/openprobe.py`; day-0 trace): the router hired only 2 hands, because it picks the smallest crew that finishes by hour 24. The forecast held back $499 and blocked the third sheep ($500). As a result:
- only 3 melons were planted on day 0;
- the third sheep came on day 5, so day-6 wool was 12 instead of 18;
- day-10 melons halved.

**Opening fixes** (switches):
- `SUB52_CHEAP_UNITS=5`: at hours 0-3 the crew never goes below 5 (4 hires cost $7).
- `SUB52_FERT_LEAD=1`: the forecast counts fertilizer from animals placed today as sold tomorrow (it is).
- `SUB52_SPEND_DOWN=1`: the forecast keeps only the net shortfall, with no one-day floor.
- `SUB52_COURIER_FINISH=1`: a unit with $800 of premium cargo first finishes the premium harvests among its next 3 stops. Before, units harvested one melon tile, walked 6 tiles to the shed, and the neighbouring ripe melons were replanned away and decayed.
- `SUB52_DUE_RIPE=1`: ripe one-time premium crops get the feed deadline in the VRP.
- Result: day 0 now matches DSM (6 melons, 3 sheep, 2 cows, $14 left). COURIER_FINISH and DUE_RIPE on their own are flat.

**Idle pockets** (`SUB52_IDLE_DROP=1`): on day 1, 3 of 5 fertilizer rode in pockets while all 5 units passed from hour 16. Idle units now walk their sellable goods to the shed, so the day-1 melon seeds get bought. Its panel result is pending.

**Where the rest of the gap opens.** The mean money gap by day (panel, `popen`):
- 0 at day 0 and $670 by day 9;
- then $5.7k (day 12), $11.6k (day 15) and $18.6k (day 18);
- then only +$5.5k more to the end ($24.1k).

**Days 9-18 are the whole problem:** the 3-quadrant set-up, the melon sale, herd growth and the wheat engine. The item gaps (panel mean per game):

| item | gap |
|---|---|
| wheat | −$7.9k (−196 units; −139 wheat tile-days to empty +80 and locked +34) |
| melon | −$4.0k |
| milk | −$3.5k (same units, worse prices) |
| fertilizer | −$1.8k |
| strawberry | −$1.8k |
| egg | −$1.0k |

In the worst game (DSM 111848696: $42k vs $85k), wheat tile-days went to empty tiles (+77), strawberries held longer (+46), more cow-days (+33), locked land (+25), structures (+22) and weeds (+13). `refplan.py` now stores per-day cash by item (`items.cash_days`), so the days 9-18 window can be split by item.

**Panel results after idle drop** (paired against `pidle`, $87.0k, ratio 0.786):

| variant | Δ per game | notes |
|---|---|---|
| `SUB52_MELON_FERT=1 SUB52_DUE_RIPE_TURN=3` | −$651 ± 537 | melon +$440, but fertilizer sales −$400 and wool −$560 (the early deadline pulls units off animal care) |
| + `SUB52_SHED_LAST=1` | −$1,228 ± 592 | fixes the traced day-10 melon loss (29 vs 12 harvested by hour 12) but costs overall |
| `SUB52_MAX_UNITS=12` | −$22.9k ± 3.9k | at our efficiency 12 units drop essential stops |
| `SUB52_MAX_UNITS=14` | +$999 ± 590 (14/23) | $88.2k, ratio 0.797 |

**Hires.** The top teams hold about $200 a day (12 units) from day 9. We spent $6-38 a day on days 2-10 (5 units, while they run 7-10) and $400-800 a day from day 14 (13-16 units). That is $4.7k more per game. `refplan` now records hire cost per day in `cash_days.HIRES`.

**Why we need more units** (DSM game, days 11-27): we do more ops, not just walk more (175 ops a day vs DSM's 164).
- PICKUP: 12.5 vs 6.3 (DSM's feeders carry wheat for many animals).
- PLACE (cash drops): 4.9 vs 0.4.
- FEED/CARE: 18-19 vs 15. DSM leaves cows unfed on alternate days (`CO--1`). The engine adds one unit per fed-and-cared day, paid on the next production. Skipping a non-production day loses one unit but saves a wheat and two ops: cows give 2 milk per production instead of 3, with half the feeding. → `SUB52_FEED_SKIP` (skip once the animal is producing, when price × 0.8 < K × (wheat + 2 × `SKIP_OP_COST`)).

**Feed-skip is the biggest single gain so far.** Paired against `pcap14` ($88.2k):

| variant | Δ per game | mean | ratio |
|---|---|---|---|
| `SUB52_FEED_SKIP=1` | +$4,307 ± 739 (21/23) | $93.4k | 0.835 |
| `SUB52_FEED_SKIP=2` | +$4,974 ± 1,157 | $94.1k | 0.841 |
| `SUB52_CHEAP_UNITS=8` (early floor) | +$1,539 ± 712 (16/23) | $90.6k | 0.811 |

The feed-skip gains are broad: wheat sales +$1.5k, hires +$0.6k, wool +$0.5k, wheat buys +$0.5k, strawberry +$0.4k, egg +$0.4k. Milk is flat: fewer units sold at better prices.

**Defaults (2026-09-25).** farm.py's defaults are now the best stack: COURIER 800, FERT_SELL_UNTIL 13, WATER_ALL, FILL_RESERVED, RESERVE_LEAD 5, SPEND_DOWN, COURIER_FINISH, DUE_RIPE, FERT_LEAD 1, IDLE_DROP, MAX_UNITS 14, CHEAP_UNITS 8, FEED_SKIP 2. A defaults-only panel (`pdef`) reproduces `pall2`: 18/23 games identical, $94.2k.

These effects stay within ±$0.5k noise, so they are not adopted yet:
- SPENT_DIG=26: +$891 ± 503;
- FERT_BUY=0 + FERT_KEEP=4: +$559 ± 537 (combined with SPENT_DIG: −$118);
- DUE_RIPE_TURN=3: +$746 ± 457.

### 9.2 The plan is the bigger lever (2026-09-25)

**DSM's plan across 12 replays** (`buildlib.py` → `src/plans.json`):
- Days 0-4 are identical in every game: ME6 + CO2 + SH3 on day 0, ME4 on day 1, ST4 on day 2, ST5-6 on day 3, ST0-1 on day 4.
- From day 6 it depends on the shops: NE with 6-12 strawberries and 5-7 animals, where the mix follows the shops (sheep with YARN_STORE, cows with ICE_CREAM/SMOOTHIE, otherwise geese). SW comes on day 9.
- Majkel follows the same pattern, with SW on day 8.
- Shops become visible at hour 0 of days 3, 6 and 9.

**A fixed consensus plan** (`PLAN_DSM`, now the default `PLAN`), run on the 24 panel worlds, loses **−$16.8k ± 2.5k** per game against each team's own plan (`pcons`). It loses on DSM's own worlds too (−$16.4k): wool −$7.5k and tomato −$4.9k, with eggs +$5.2k. The herd and crop mix must follow the shops.

**Chooser** (`SUB52_CHOOSE=6,9`, library `src/plans.json` from DSM and Majkel, 22 plans). At hour 0 of those days, the plan whose shop prefix matches ours (multiset, then common count, then prefix, then money) supplies all events from that day on. Past events keep their indices, and future reservations are rebooked. With a switch, empty housing counts as ready housing for matching animal events. `refplan` with `REFPLAN_PLAN=default` runs our own plan and chooser instead, leaving the game's own episode out of the library.

**End to end** (`tools/e2e.py`): our agents against real rivals in the Kaggle env, with no forced shops and paired seeds. Timing: sub 52 takes 49 s a game; 18 steps exceed 1 s, using 4.9 s of overage (actTimeout is 1 s, runTimeout 1200 s).

**Chooser, full panel** (`pchoose`, days 6 and 9, 22-plan library): −$2,400 ± 3,287 vs the fixed consensus plan (13/23 wins). That is no gain. With 22 plans, most 2-shop sets have no exact match, so the pick falls to the richest plan with one shop in common.

**End to end, final** (8 seeds × 2 seats vs cha22):

| agent | money | margin | wins |
|---|---|---|---|
| sub 52 | $81.8k | −$41.6k | 0/16 |
| sub 53 | $90.7k | +$0.3k | 12/16 |

Paired, sub 52 is −$41.9k ± 2.0k behind sub 53.

### 9.3 Exact routing benchmark and the plan against cha22 (2026-09-25)

**Router vs exact solvers** (`tools/routedump.py` records the hour 0-3 routing instances of real games, 375 instances from 4 games vs cha22):
- CP-SAT on the full 75-stop × 14-unit model (`tools/cpvrp.py`) finds nothing useful in 60 s; its bound stays weak.
- OR-Tools' routing solver (`tools/orvrp.py`: guided local search, pickups as optional shed visits with input counters, soft deadlines, fib hire costs), 30 s per instance, 79 hour-0 instances from day 10:
  - units: same in 68 cases, one fewer in 7 (days 15-27), 3-4 fewer on day 29 (only the CHEAP_UNITS morning floor);
  - hire cost −$19 per instance; deadline lateness 28 → 16 turns; moves −1.6.
- routing.py itself, with 120k evaluations instead of 30k (`tools/routebudget.py`), finds fleets $44.6 cheaper per instance than it did in the games, which beats OR-Tools on hire cost by $29. It takes 1.1 s on average and 2.4 s at most. 480k evaluations add nothing.
- A higher lateness weight trades hires for punctuality: `SUB52_LATE=6` −$32 per instance with lateness 25; 15 → −$30 with lateness 24.
- **End to end vs cha22** (seeds 9800001+, 16 × 2 seats, paired):

| variant | margin change | own money change |
|---|---|---|
| 120k evaluations | +$689 ± 691 | −$411 |
| 120k + LATE 6 | +$92 ± 1,714 | −$3,648 |

  Base sub 52 here: $72.2k vs $126.0k, margin −$53.9k, 0/32 wins. **The router is not the bottleneck.** `SUB52_ROUTE_EVALS` now defaults to 120000 (neutral, about 20 s more per game).

**Labor audit** (`submission_57/tools/labor.py`, now accepts `sub52`): from day 11 sub 52 runs 0.52-0.54 ops per unit-turn with zero idle and 0.85-0.95 moves per op, which is tape parity (0.53, 0.80). Days 0-5 idle 41% (8 cheap morning hands, about $33 a day).

**Plan vs cha22.**
- `SUB52_DEFAULT_PLAN=sub50` (the tape's farm): **+$9,070 ± 2,818 margin** vs the DSM consensus plan (n=32 paired). That is still −$44.1k: $75.0k vs cha22's $119.1k, 0 wins. It is now the default.
- Item anatomy on 2 games with the tape plan (cha22 minus us):
  - wool −$19k to −$35k: 129-132 vs 221-282 units, because FEED_SKIP halves care on sheep;
  - carrot −$10k to −$12k: the plan's filler has no carrots;
  - tomato −$21k: cha22's tomato crew;
  - fertilizer −$5k to −$6k;
  - melon −$5.7k: same units, sold after cha22;
  - wheat +$8k to +$10k in our favor.
- Plan-setting variants on the tape plan, all within noise (worlds diverge, so SE is about $2.4k):

| variant | margin change |
|---|---|
| FEED_SKIP 0 | −$718 ± 2,399 |
| FEED_SKIP 1 | +$2,018 ± 2,442 |
| CARROT_FRAC 0.2 (`SUB52_CARROT_FRAC`) | −$952 ± 1,992 |

**Where the −$44k lives:** with the same plan, the executor earns about $15k less than the tape and gives cha22 about $29k more. The routing and labor numbers above rule out unit work. What is left is **what** gets produced and sold **when**: the tape's shop-driven layers (herd swap, tomato crew, carrot), its sale and race layers, and the melon timing. Next: a per-item, per-day anatomy of sub 52 vs sub 54 on the same seeds against cha22.

## 10. The reactor: DSM's shop reactions planned by farm.py (2026-09-26)

Goal (user): beat sub 58 with an agent that plans DSM's reactions itself (sub 59 showed the edge over sub 58 is the reaction to shops 4-6, and tape routing cannot carry it). Base: farm.py.

**Reactor fit** (`tools/fit_reactor.py` → `src/reactor_params.json`, 1.5 MB). One gradient-boosted model per daily decision, fitted on 915 DSM games (`scratch/dsm_bc/rows.jsonl`, 26.7k seat-days). It uses structural features only: day, cash, land, own and rival tile composition, shed animals, seeds and shops. There are no market-price clocks. `src/reactor.py` evaluates the exported trees without sklearn. Grouped CV R² by game:

| decision | R² |
|---|---|
| strawberry | 0.88 |
| tomato | 0.73 |
| carrot | 0.82 |
| melon | 1.00 |
| wheat | 0.78 |
| cow | 0.94 |
| sheep | 0.92 |
| goose | 0.87 |
| land | 0.99 |
| hires | 0.98 |

Predicted totals are within 0.5% of the true ones.

**Harness.** `tools/e2e.py` gains:
- variant specs `sub52:KEY=VAL;KEY=A+B`;
- `E2E_CRN=1` (sub 58's shop patch; worlds pair 16/16);
- `E2E_ITEMS=1` (per-item ledger for both seats);
- `sub58` in the registry.

Summaries come from `tools/e2esum.py` (paired Δ) and `tools/e2eitems.py` (item anatomy). The data is in `validation/e2e/r2.jsonl` and `r3.jsonl` (seeds 9900001+, 8 seeds × 2 seats vs sub 58).

**Timeout bug (every variant).** Hour 0-3 routing ran 2.5-5 s on 13-hand farms. That exhausted the 60 s overage bank, and the agent died on day 21 while still reporting DONE. `SUB52_PACE_OVERAGE=1` (default) gives each solve 0.8 s plus a fair share of `obs.remainingOverageTime` over the remaining hour 0-3 solves.

**Results, paired, CRN vs sub 58 (n=16 unless noted):**

| variant | Δ margin vs sub 52 | notes |
|---|---|---|
| `REACTOR=1` (full DSM daily plan) | −$15.5k ± 2.2k | own −$3.0k, sub 58 +$12.4k. Out of distribution: our state lags DSM's, so it keeps planting late strawberries (46 plantings over 19 days, 5.8 units each vs 7.5); yarn worlds −$25k |
| `REACTOR=2` (shop-specific delta on the sub50 plan, once per shop reveal) | +$4.9k ± 1.1k | delta = prediction with our shops − mean over 24 random shop draws of the same count, same state |
| + `REACTOR_NEG=1` (negative deltas cancel pending base events) | +$5.7k ± 1.1k | yarn: +sheep, −strawberry, −cow |
| + `REACTOR_FULL=CARROT` (carrots from the full daily prediction) | +$6.6k ± 1.5k | +$1.0k ± 0.5k over NEG (n=24) |
| + `REACTOR_FULL=CARROT+GOOSE(+TOMATO)` | −$10k to −$12k vs FULL=CARROT | refuted: sub 58 gains +$5.8k |
| + `COURIER_CAP=1500` | **+$7.8k ± 1.0k** | +$1.2k ± 1.1k over FULL=CARROT. Day-10 melons rode in pockets overnight because COURIER_FINISH kept a unit harvesting a 6-tile melon row |
| `SKIP_EXEMPT=SHEEP` | −$0.6k ± 0.5k alone, −$1.5k on NEG | refuted |
| `DUE_RIPE_TURN` 8 / 10 | +$0.1k / +$0.5k (n=8) | noise |

Refuted reactor designs:
- daily delta re-prediction: the sheep reaction ran away to +27 sheep;
- a 3-day window predicted from the reveal-day state: double-counts (36 sheep);
- the reveal-day prediction alone carries about 70% of DSM's own reaction.

**Where we stand.** The best stack is `SUB52_REACTOR=2 SUB52_REACTOR_NEG=1 SUB52_REACTOR_FULL=CARROT SUB52_COURIER_CAP=1500`: $72.2k vs sub 58's $101.4k, a margin of **−$29.2k ± 1.1k, 0/16 wins**. This is below the kill line (−$10k), so no submission.

**Per-item gap, best stack vs sub 58** (cash per game; items total −$25.6k; hires 305 vs 265):

| item | gap | why |
|---|---|---|
| milk | −$5.8k | 168 vs 210 units |
| fertilizer | −$4.9k | 232 vs 326 units |
| melon | −$4.6k | same units; sub 58 sells at hours 9-15 of day 10, we sell at 14-19 |
| wool | −$3.7k | 116 vs 136 units |
| strawberry | −$3.4k | |
| wheat | −$2.2k | |
| egg | −$1.6k | |
| carrot and tomato | about +$0.7k | |

The rest of the gap is animal volume (milk, fertilizer, wool and eggs are all short in units) plus melon timing. That is the executor's herd timing on the same sub50 plan (§9: herd up to 8 days late), not the plan. The reactor has done its job: shop reactions are worth +$6.6k. The executor is still about −$29k.

### 10.1 Oracles: what is worth optimizing (2026-09-26)

**Tool.** `tools/oracle.py` holds engine patches that remove one constraint for our seat only. `e2e.py` installs them per game from the spec key `ORACLE=a+b`. The same agent plays the same CRN world, so the paired Δ margin is the most that fixing that part can buy.

**Harness fixes found along the way:**
- Routing is now deterministic. With `PACE_OVERAGE`, the time budget is spent as evaluations (`SUB52_EVAL_RATE` 60k per budget-second; the wall clock is only a 2.5× safety cap). Before, the same spec gave ±$1k in the same world.
- `e2esum` and `e2eitems` drop dead or errored rows and keep the latest row per game.
- Never edit src/ while runs are in flight. Workers reload farm.py per job, and a farm/routing version mismatch killed 14 games (errors=719).

**Base:** best stack (`REACTOR=2;REACTOR_NEG=1;REACTOR_FULL=CARROT;COURIER_CAP=1500`), vs sub 58, 16 paired games, margin −$27.7k.

| oracle | Δ margin | own | sub 58 |
|---|---|---|---|
| **deliver** (harvested goods except wheat go straight to the shed) | **+$12.7k ± 0.4k** | +$5.6k | −$7.1k |
| deliver@3 / @6 / @12 (goods arrive 3 / 6 / 12 turns after harvest) | +$10.1k / +$7.3k / +$2.8k | | |
| deliver strawberry only | +$6.5k | | |
| deliver milk, wool, egg only | +$4.5k | | |
| deliver melon only | +$3.9k | | |
| deliver carrot, tomato only | +$1.6k | | |
| hire (hires free) | +$7.3k | +$6.7k | |
| water (auto-water) | +$1.6k | | |
| loan ($3k on days 1-29) | +$0.8k | | |
| care (auto-care) | −$0.6k | | |
| autofeed (feed wheat charged as a deferred debt) | −$4.2k | | |
| autofert | −$0.1k | | |
| all (autofeed, care, water, autofert, deliver, hire) | +$23.8k | +$7.9k | −$15.9k |

Two oracle bugs, both fixed:
- `feed` and `fert` charged cash at once, which starved day-0 cash. Use `autofeed` / `autofert` instead.
- **Foresight** (the reactor sees the next 1 or 2 shops early): +$0.5k / +$1.0k ± 1k. Plan timing is not the lever.

**Reading.**
- Delivery latency is the lever: about $1k per turn of latency, mostly strawberries and animal products, and half of it comes out of sub 58's pocket.
- Sub 58 is not fast either (`tools/latency.py`, pocket turns per unit; the one number is for both seats):

| item | us | sub 58 |
|---|---|---|
| strawberry | 7.6 | 10.1 |
| milk | 9.6 | 9.3 |
| egg | 10.2 | 9.0 |
| melon | 10.9 | 4.9 |
| wool | 13.3 | 6.3 |
| carrot | 10.0 | 8.2 |

  Delivery in about 3 turns would win the race.
- Care, feed, fertilizer and cash are not levers. The hire bill ($7.3k) is, but capping units does not recover it.

**Executor levers tried against the oracle (Δ margin vs base, n=16):**

| lever | Δ margin |
|---|---|
| COURIER 400 | −$1.7k |
| COURIER 250 | −$3.2k |
| COURIER_FINISH=0 | −$2.2k |
| PASS_DROP 2+300 (detour via the shed when it costs ≤ 2 turns) | −$0.1k |
| PASS_DROP 2+150 | −$0.5k |
| PASS_DROP 4+300 | −$0.4k |
| FEED_SKIP 0 | −$4.8k |
| FEED_SKIP 1 | +$0.3k |
| MAX_UNITS 13 | +$0.2k |
| HOLD (cargo hold time in the route cost) | harvests later: −$13k on 1 game |

Simple rules don't buy delivery. Couriers cost labor, and routes aren't shaped to pass the shed.

**Layout: where the top farms put things** (`tools/dsm_layout.py`, DSM's end-of-day grids from 915 games; `tools/latency.py` also prints our and sub 58's layout). DSM's map is stable.

Mean shed distance by tile use:

| use | DSM | ours | sub 58 |
|---|---|---|---|
| cows | 1.6 | 1.3 | 1.3 |
| sheep | 1.7 | 1.3 | 2.0 |
| geese | 2.0 | 1.5 | 3.0 |
| melon (days 0-10) | 3.5 | **5.7** | 3.9 |
| wheat | 4 | 3-4.6 | 5.5 |
| strawberry | 5 | 4.8 | 3.9 |
| tomato | 5 | — | — |

- Where DSM puts them: animals in a ring around the shed; wheat in the middle ring; strawberries on the outer rows (NW/NE rows 0-2, SW rows 8-9); tomatoes in the far corners.
- cha22 hard-codes the same animal ring (sheep lane at (5,5)-(7,6)).
- Our layout already matches, except melons: crop events sort by −shed distance, and our melon pocket time is 10.9 turns vs sub 58's 4.9.

Delivery levers (Δ margin vs base, n=16, none adopted):

| lever | Δ margin |
|---|---|
| `PREMIUM_NEAR=MELON` (target shed distance `NEAR_DIST` 3) | −$0.7k ± 0.7k |
| `PREMIUM_NEAR=STRAWBERRY+TOMATO` (nearest tiles) | −$3.3k (sub 58 +$2.5k) |
| + MELON | −$9.7k |
| `DROP_EVAL=1` (router models the courier trips) | −$3.0k ± 1.7k |
| + `HOLD_ABS` 0.0005 (absolute delivery-time cost) | −$2.4k |
| + `HOLD_ABS` 0.002 | +$0.8k ± 0.7k |
| + `HOLD_ABS` 0.005 | +$0.3k ± 1.0k |
| + `HOLD_ABS` 0.002 + `PREMIUM_NEAR=MELON` | −$3.4k |

**Conclusion.** The delivery value (about $1k per turn of latency; +$10k at 3 turns) is not reachable by layout, courier thresholds, pass-by drops or route-cost tweaks. DSM keeps strawberries far and still delivers fast, so it is crew organization. DSM units stay in one quadrant (83% of ops), sweep neighbouring tiles and run about 12 units. The next build is a zone-crew executor. Each crew owns a quadrant's premium tiles, runs sweep order, and makes timed shed runs after the town drains (hour ≡ 1 mod 4). It should be scored against the deliver@3 oracle.

### 10.2 Delivery timing, load deaths, and the executor ceiling (2026-09-26)

**Where the delivery value is (`tools/timing.py`, seed 9900001, best stack vs sub 58).** Our premium goods reach the shed at the end-of-day drop and sell into the hour-0 glut:

| item | harvest hour, us / sub 58 | shed-arrival hour, us / sub 58 | sale price, us / sub 58 |
|---|---|---|---|
| strawberry | 15.3 / 9.9 | 23.9 / 20.5 (227 of 235 ours overnight) | $55 / $72 |
| melon | 10.9 / 8.5 | 21.1 / 13.6 | $188 / $233 |
| milk | 7.6 / 7.8 | 20.7 / 17.4 | $89 / $101 |
| wool | 8.9 / 7.0 | 21.4 / 14.4 | $39 / $72 |

- `HOLD` only charged pocket time after the harvest, so it rewarded harvesting late.
- Melon is a pure race: each melon sold moves the price about $0.9. The first seller on day 10 gets about $270 and the last about $100.

**Labor (`tools/labor.py`).**
- Ops per unit-turn are the same: 0.49 for us, 0.51 for sub 58.
- We make 573 more moves, 148 more waters and 98 more fertilizes, but 143 fewer feed and care ops (`FEED_SKIP`).
- Our hire bill is $6.9k vs $3.9k.
- The herd is the same (9 cows vs 8, 6 sheep, 3 geese) and strawberries are 33 tiles each, but we sell 164 milk to their 210.

**Load deaths.** Batches d1/d2 ran 11 workers plus diagnostics.
- Under that load the agent's 60 s overage bank ran out, and it stopped acting (status stays DONE). Example: the base on seed 10214188 died on day 27 at $69k; unloaded it finishes at $83k.
- Unloaded, a game uses about 13 s of overage and ends with 47 s left. At 8 workers it ends with 12-19 s.
- Fixes:
  - `SAFE_OVT` (default 30 s): below it, the router's wall-clock cap equals its budget.
  - e2e rows record `ovt` and `alive`; e2esum and e2eitems exclude dead games.
  - Snapshot runs with `E2E_SRC`, so src/ can be edited during a run.
- d1/d2 deltas (±$20-55k per game) are void. d3 reran them at 8 workers: no deaths, SE ±$0.6-1k.

**Levers (d3, 16 paired CRN games vs sub 58; base −$27.8k ± 0.8k, 0/16):**

| variant | Δ margin |
|---|---|
| `DUE_RIPE_TURN=4 RUSH_W=10 MELON_COURIER=1 PREMIUM_NEAR=MELON` (melon race) | +$0.4k ± 0.9k |
| `DUE_PREM=8` (premium harvest deadline) | −$2.1k ± 0.8k |
| `COURIER_DONE=200` (deliver after the last premium harvest) | −$2.6k ± 0.9k |
| `WATER_ALL=0` | −$4.8k ± 0.6k (sub 58 +$4.1k) |
| `WATER_ALL=0 FEED_SKIP=1` | −$4.0k ± 0.8k |
| `FEED_SKIP=0 MAX_UNITS=16` | −$5.9k ± 0.7k |

Every lever that buys earlier delivery or more animal output spends labor that costs more than it earns.

**Executor ceiling (d4, combined engine oracles on our seat):**

| | margin vs sub 58 | wins |
|---|---|---|
| base | −$27.8k | 0/16 |
| instant delivery + free hires | −$7.1k ± 0.8k | 0/16 |
| + free feed, care and water | −$4.0k ± 0.8k | 2/16 |

**Conclusion.** A perfect executor on this plan still loses to sub 58, so a zone-crew rewrite cannot close the gap alone. The realistic share of the +$24k ceiling is much less than all of it. To beat sub 58, farm.py needs a plan better than DSM's tapes and a near-perfect executor. Stop investing in farm.py as the vehicle to beat sub 58.

## 11. Plan search under the perfect-executor oracle (2026-09-27, stopped early)

Question: with execution removed as a constraint, can any plan beat sub 58?

Setup:
- `SUB52_THETA` in farm.py and reactor.py sets the plan parameters:
  - `m_<KIND>` scales the base counts;
  - `add_<KIND>` adds animals or crops on day 0;
  - `shift` moves base events after day 4;
  - `land:d1/d2/..` sets the land days;
  - `carrot` sets the filler's carrot share;
  - `g_<WHAT>` / `f_<WHAT>` are gains on the reactor's delta and full predictions.
  - Empty θ = unchanged.
- The base is the best stack plus `ORACLE=deliver+hire+autofeed+care+water`, vs sub 58, CRN.
- Data: `validation/e2e/p1.jsonl`.
- Stopped by the user at 116/320 games, so each row has 6 paired games (3 seeds × 2 seats).
- Base margin on these seeds: −$2.8k.

| variant | n | Δ margin | Δ own | margin |
|---|---|---|---|---|
| `land:5/8` | 6 | +2.0k ± 0.2k | +2.3k | −0.9k |
| `f_CARROT:1.5` | 6 | +0.3k ± 0.2k | +0.3k | −2.5k |
| reactor gains ×2 | 6 | +0.3k ± 0.9k | +2.1k | −2.5k |
| `add_GOOSE:4` | 6 | +0.1k ± 0.4k | +4.8k | −2.7k |
| `land:6/9/10` | 6 | +0.0k ± 0.5k | −0.9k | −2.8k |
| `shift:-2` / `shift:2` | 6 | −0.9k / −4.7k | | |
| reactor off (gains 0) | 6 | −4.0k ± 1.1k | −3.1k | −6.9k |
| `DEFAULT_PLAN=dsm` | 4 | −3.8k ± 3.6k | −1.8k | −4.9k |
| scaling cows, sheep, strawberries or melons ×0.5-1.5 | 6 | −2.9k to −17.0k | | |

Reading:
- Sub 50's quantities are a sharp optimum. Halving a herd raises our own money but hands the market to sub 58: cows ×0.5 gave own +2.2k, margin −17k.
- Only timing pays: land one day earlier gives +$2k, and the shop reactions are worth about $4k.
- No variant reached a positive margin even with perfect execution.
- About 150 ladder teams do beat sub 58. The difference points to tempo (earlier herd and land, financed by early cash) rather than quantities.
- Not pursued further (user).

### 11.1 Tempo round: real executor vs oracle (2026-09-27)

Setup:
- `SUB52_THETA` has a new key, `ashift`, which moves only the base animal events after day 0, never earlier than day 1.
- Best stack vs sub 58, CRN, fresh seeds 9950001+ (8 × 2 seats), every variant both without and with `ORACLE=deliver+hire+autofeed+care+water`.
- Data: `validation/e2e/p2.jsonl`; 288 games, 0 errors, 0 dead.

| variant | real Δ margin | real margin | oracle Δ margin | oracle margin (wins) |
|---|---|---|---|---|
| base | | −28.2k (0/16) | | −1.2k (6/16) |
| reactor gains ×2 | +4.1k ± 2.2k (own +0.9k) | −24.1k | +2.7k ± 1.6k | +1.4k (8/16) |
| reactor gains ×1.5 | +1.9k ± 1.4k | −26.3k | +2.6k ± 1.4k | +1.3k (6/16) |
| `ashift:-1` | +0.6k ± 0.9k | −27.6k | +1.8k ± 0.6k | +0.6k (8/16) |
| `ashift:-2` | +0.8k ± 0.7k | −27.4k | +1.1k ± 0.8k | −0.1k (7/16) |
| `ashift:-3` | −1.7k ± 0.5k | −29.9k | −1.4k ± 0.7k | −2.6k (4/16) |
| `land:5/8` | −1.4k ± 0.6k | −29.6k | +2.1k ± 0.5k | +0.9k (8/16) |
| `land:4/7` | −2.7k ± 0.9k | −30.9k | +0.8k ± 0.5k | −0.5k (8/16) |
| `land:5/7/9` | −24.2k ± 1.6k | −52.4k | +0.9k ± 0.7k | −0.3k (8/16) |

Reading:
- **With the real executor, nothing wins: 0/16 everywhere.** The best is reactor gains ×2 at −$24k. Most of its gain comes out of sub 58's pocket; our own money moves only +$0.9k.
- **Earlier land helps only with the oracle.**
  - With the real executor, earlier land loses.
  - A third quadrant on day 9 costs −$24k for real, but is neutral with the oracle.
  - The oracle's cash parts (free hires, feed as a deferred debt) are what make faster tempo affordable. Cash flow in the opening is binding, not the plan.
- **With the oracle, the best tempo variants are only coin flips:** +$0.6k to +$1.4k, about 8/16 wins. Tempo is worth about $2-3k, so the plan headroom stays small even with perfect execution.

## 12. Copying the top teams' opening cash engine (2026-09-27)

**Opening anatomy** (`tools/dumpgames.py` saves e2e games as replays, then `tools/opening.py`; 8 games per side, seeds 9950001+, vs sub 58, compared with 12 DSM replays):

| | us (sub50 plan) | DSM |
|---|---|---|
| day-0 herd | 2 cows, 2 sheep | 2 cows, 3 sheep |
| day-6 wool | 11 units, $2.2k | 18 units, $3.8k |
| day-6 buys | NE, 1 cow, 1 goose | NE, 3 cows, 2 sheep, 2 geese |
| day-9 wool | 0 | 12 units, $2.2k |
| SW | day 11 | day 9 |
| fertilizer sold, days 1-9 | 44 | 48 |

DSM compounds its wool: day-6 wool buys the herd, and day-9 wool buys SW.

**Executor defects found when running DSM's timetable (`DEFAULT_PLAN=dsm`):**
- **Day 0.** One hand carried every animal and built each pasture in turn, so the third sheep was placed on day 1 and its wool slipped to day 7. Other hands were idle from hour 10.
  - Fix: `SUB52_DUE_PLACE=8` (`PLACE_W` 3) gives placement stops a VRP deadline. All 5 animals are now placed by hour 8, as DSM does.
- **Day-9 wool rode in pockets until midnight.** 3 wool (about $530) is below COURIER 800, so it sold at $125 at hour 0 instead of $177 at hour 2 (sub 58 sells first).
  - Fix: `SUB52_OPEN_COURIER=300` before `OPEN_UNTIL`=12.
- **FEED_SKIP skips sheep care on off-days**, giving 3 wool a cycle instead of DSM's 4.
  - Fix: `SUB52_OPEN_SHEEP=1` before day 12.

**Result** (real executor, 16 paired CRN games vs sub 58, `validation/e2e/p3.jsonl`; base margin −$28.2k, own $79.0k, 0/16):

| variant | Δ margin | Δ own |
|---|---|---|
| DUE_PLACE=8 | −1.5k ± 1.0k | −0.6k |
| + OPEN_COURIER=300 | −0.9k ± 0.5k | −0.6k |
| + OPEN_SHEEP=1 | −0.5k ± 1.0k | −0.4k |
| + both | −1.9k ± 0.9k | −1.1k |
| + both + reactor gains ×2 | +3.3k ± 1.8k | +0.6k |
| DEFAULT_PLAN=dsm | −6.4k ± 2.1k | −5.5k |
| dsm + DUE_PLACE | −9.8k ± 2.0k | −7.8k |
| dsm + DUE_PLACE + both | −8.5k ± 1.8k | −6.3k |
| dsm + all + gains ×2 | −6.3k ± 1.5k | −6.5k |

Reading:
- The opening fixes work mechanically: the herd arrives on time and day-6 wool reaches $3.5k.
- They do not pay over the whole game: all are within noise or negative.
- DSM's timetable on our executor is worse by −$6k to −$10k.
- Reactor gains ×2 is the only consistent win (third time: +$3-4k).
- The divergence vs sub 58 opens at days 10-13: at day 13 sub 58 has $21.5k, we have $11.5k.
  - Melons: sub 58 sells 60 on day 10 for $14.8k; we sell 42 on day 10 and the rest on days 11-12, for $11.4k in total.
  - Wheat trading: sub 58 buys $27.6k and sells $26.2k on days 0-12.
- So the opening is not our bottleneck. The gap is days 10-18.

## 13. Midseason: DSM adapts, we don't (2026-09-27)

**The user noted that sub 58 matched DSM through day 13 and still lost.** Ladder episode 113523578 (`submission_58/AUDIT_2026-09-26.md`):
- sub 58 led by $3.3k at step 312;
- DSM led by $16.9k at step 456 and won by $27.3k.

In the whole ladder history (6 subs, 824 episodes) it is our only game against a top-10 team.

**Tool.** `tools/midseason.py DIR|FILE TEAM D0 D1 n` reports, per item and day:
- harvested and sold units (sales from the holdings outflow, cash from `anatomy.market_cash`);
- the FIFO harvest-to-sale lag;
- FERTILIZE ops by crop;
- herd and premium tiles at the end of each day.

**DSM vs sub 58 (that game, days 10-22):**
- **Strawberries:** 232 vs 161 harvested, $37.1k vs $22.5k. The sale lag is the same (~10 turns). DSM had 29 strawberry tiles at day 10, sub 58 had 20.
- **Eggs:** 10 geese vs 5, $9.5k vs $3.9k.
- **Wool:** sub 58 had 6 sheep in a world where wool crashed to $2-15, so 55 wool brought $748.
- **Fertilizer on strawberries:** similar, 65 vs 49 ops.

**Across 12 DSM replays**, the farm follows the shops. At day 18: 12.9 tomato tiles, 7.7 sheep, 4.9 geese; carrots 13.8 by day 22.
- Our farm and sub 58's are near-static: about 0 tomato tiles, 6 sheep, 35 strawberries in every world.
- Against sub 58, our own losses are execution: milk 104 vs 123 harvested (FEED_SKIP), selling after sub 58, and the melon race.

**Reactor strength** (fresh seeds 9970001+, vs sub 58 and cha22, 16 games each; `validation/e2e/p4.jsonl`; base margin −$29.6k / −$28.8k):

| gains (`THETA g_`) | vs cha22 | vs sub 58 |
|---|---|---|
| all ×2 | +6.4k ± 1.4k | +5.2k ± 1.4k |
| all ×3 | +7.3k ± 1.9k | +6.4k ± 1.6k (own −1.1k) |
| all ×4 | +3.0k ± 2.8k | +4.1k ± 2.4k (own −4.8k) |
| ×2, GOOSE and TOMATO ×4 | +5.9k | +4.2k |
| ×2, TOMATO ×6 | **+7.3k ± 1.3k** | **+6.7k ± 1.3k** |
| ×2 + `REACTOR_FULL=CARROT+TOMATO` | +6.6k | +6.7k |

- Shop reactions are the confirmed lever, and tomatoes (pizza) are the most under-used.
- Absolute margins are still −$21k to −$23k.

**Stacking round** (fresh seeds 9990001+, vs sub 58 and cha22, 16 games each; `validation/e2e/p5.jsonl`).
- The base is the new best, B = gains ×2 with TOMATO ×6.
- B's margin is −$29.4k vs sub 58 and −$28.8k vs cha22.

| variant (vs B) | vs cha22 | vs sub 58 |
|---|---|---|
| old best stack (no gains) | −1.8k ± 1.3k | −1.2k ± 1.5k |
| + REACTOR_FULL=CARROT+TOMATO | +0.4k | −0.5k |
| FEED_SKIP=0 | −1.8k (own −4.6k) | −1.9k (own −4.7k) |
| SKIP_EXEMPT=COW | −2.0k | −2.1k |
| SKIP_EXEMPT=COW+SHEEP | −2.3k | −2.9k |
| STRAWBERRY gain 3 | −2.1k | −2.3k |

Reading:
- On these seeds, B beats the old stack by only $1.2-1.8k, against +$6.7-7.3k on p4.
- Pooled over four seed sets, the reactor gain is worth about +$3-4k. It depends on the world: it only pays when the relevant shops appear. The p4 figure carried winner's-curse inflation.
- Milk volume is not worth its labor: FEED_SKIP off loses about $4.7k of our own money.
- Every variant is still at −$29k or worse.

## 14. Crew anatomy: DSM does not deliver fast; the gap to sub 58 is wheat, melons and fertilizer (2026-09-27)

The zone-crew rewrite (§10.1) assumed DSM wins by getting premium goods to the shed fast. Measured before building it.

**Tools.**
- `tools/tape2replay.py` rebuilds full replays from the compact DSM tapes. The engine re-steps the seed and both seats' actions, and all 12 games tested match the tape's final money.
- `tools/crewtrace.py` reports, per seat, for days D0-D1:
  - pocket latency;
  - shed deliveries by hour;
  - trips between shed visits;
  - quadrant share of each unit's ops;
  - sales by hour and price;
  - an op strip of one day per unit.
- `scratchpad/cashcmp.py` compares market cash by item and phase, US vs RIVAL (anatomy.market_cash).

**Crews, days 11-27.** DSM: 12 ladder games. Us (B) and sub 58: 8 CRN games against each other.

| | DSM | us | sub 58 |
|---|---|---|---|
| units/day | 12.0 | 12.5 | 11.5 |
| ops / moves per unit-turn | 0.58 / 0.41 | 0.53 / 0.47 | 0.54 / 0.41 |
| ops in modal quadrant | 94% | 93% | 92% |
| pocket turns, strawberry / milk / wool / egg | 7.6 / 6.7 / 8.5 / 11.7 | 7.6 / 10.0 / 9.9 / 7.9 | 9.6 / 9.1 / 8.2 / 8.7 |
| premium shed deliveries per unit-day | 0.28 | 0.23 | 0.24 |

- DSM is not faster to the shed than we are, and we already work in zones.
- The deliver oracle (+$12.7k) is a ceiling that nobody reaches, so it does not locate the gap.
- DSM does sell on the drain clock (hours 1, 5, 9, 13, 17, 21: the turn after each 4-turn town drain). We sell every hour, and most premium goods sell at hour 0.

**Where our −$26.5k vs sub 58 is** (same 8 games, market cash, us minus sub 58):

| item | d0-10 | d11-27 | d28-29 | total |
|---|---|---|---|---|
| wheat net (sell − buy) | +0.2k | −6.1k | −1.5k | **−7.4k** |
| melon | −8.8k | +3.3k | 0 | **−5.6k** |
| fertilizer (sell − buy) | −0.5k | −4.2k | +0.2k | **−4.5k** |
| milk | −1.7k | −1.3k | −0.8k | −3.8k |
| strawberry | 0 | −2.9k | +0.5k | −2.4k |
| wool | −0.6k | −0.8k | −0.6k | −2.0k |
| tomato | 0 | +1.8k | +0.5k | +2.3k |
| hires (§10.2) | | | | about −3k |

- **Wheat:** sub 58's wheat pump (sub 39 MPC) trades $218k / $228k of wheat in days 11-27; we trade $5k / $8k.
- **Melons:** on day 10 sub 58 sends 7-8 units to water and harvest one melon tile each at about hour 5. They carry the melons straight back, so the melons sell at hours 9-11 at $242. Our units harvest at the same time but finish their routes first, so our melons sell at hours 20-22 and at day 11, hour 0 ($188).
- **Fertilizer:** from day 13 (`FERT_SELL_UNTIL`) we spend our fertilizer on crops; sub 58 sells it.

**Built:** `src/pump.py` ports sub 39's pump and unwind as a market layer after farm.py's action (`SUB52_PUMP=1`).
- On an entry turn, farm.py's own wheat sale is deferred.
- The unwind sells at least the pumped units.
- Smoke test: days 11-27 wheat buys $81k / sells $85k.

**Round p6** (fresh seeds 9995001+, vs sub 58 and cha22, 16 games each; `validation/e2e/p6.jsonl`) tests PUMP, `FERT_SELL_UNTIL=30`, the melon race (`DUE_RIPE_TURN=6 RUSH_W=10 MELON_COURIER=1`) and all three together, against B.

**Round p6 result** (vs B; 16 paired games per cell; 160 games, no deaths):

| variant | vs cha22 | vs sub 58 |
|---|---|---|
| PUMP=1 | −12.3k ± 1.1k (own −6.7k) | −4.9k ± 1.5k (own −2.7k) |
| FERT_SELL_UNTIL=30 | −17.9k ± 1.6k | −17.5k ± 1.9k |
| melon race | −1.6k ± 0.9k | −0.1k ± 0.7k |
| all three | −23.4k | −18.6k |

B's margin is −$25.3k vs cha22 and −$27.1k vs sub 58, 0/16 wins against each.

Reading:
- **Fertilizer on our crops is worth about $18k.** Sub 58 sells its fertilizer because its farm cannot use it. The −$4.5k fertilizer line in the cash table is not a gap.
- **The pump is refuted as a port.** On seed 9995001 (paired B vs B+PUMP, `scratchpad/pumpdiff.py`):
  - In seat 1 our layer never fires: it detects the rival pumping and backs off.
  - In seat 0 our pump crowds out sub 58's. We lose $2.5k net on wheat. Sub 58 stops pumping and earns **+$12.1k**: wool +7.4k, strawberry +3.3k, milk +2.2k.
  - So sub 58's pump costs sub 58 its own premium sales, probably through shed room and order slots. Its wheat turnover was never an advantage to copy.
- **The melon race is neutral.** The sale-price difference does not survive against a rival racing the same melons.
- **The cash-table gaps are not transferable levers.** Each item is part of sub 58's whole system: its market cash is not a list of separable losses. farm.py stays at −$27k vs sub 58.

## 15. Can any plan for sub 52 beat sub 58? Melon strike, mirror decomposition, handover (2026-09-27)

Goal set by the user: plan sub 52 so that it beats sub 58. Every run is vs sub 58, fresh CRN seeds 9995001+ (8 worlds, seat 0; CRN worlds are seat-symmetric), `E2E_ITEMS=1`.

**Melon strike** (`SUB52_STRIKE`, off by default; `validation/e2e/s1.jsonl`, `s2.jsonl`).
- Mechanism: melons can't be harvested before age 10 (`first_yield_day`). Only the town center drains melons (1 a day). So on day 10 the first ~70 melons sell at about $240 and the next ~70 at about $150.
- Sub 58's first melon sale moves the price at hour 10. B sells at hours 12-24 ($169 a unit, sub 58 $232).
- The strike: from hour 0, units run shed → ripe melon → shed and DROP, so the melons sell that turn. Hires are sized to the melon count, and routes are re-planned when the strike ends.
- A day-reset trap: every unit restarts on a shed tile each day (hands from hour 1), so nothing can be pre-positioned.

| variant (vs B, n=8) | Δ margin | Δ own | Δ sub 58 |
|---|---|---|---|
| STRIKE=1 | −2.5k ± 2.1k | −0.5k | +2.1k |
| STRIKE=1, melons ring 1 (`PREMIUM_NEAR=MELON NEAR_DIST=1`) | −7.9k ± 2.3k | −1.2k | +6.8k |
| STRIKE=1, melons ring 2 | −2.1k ± 1.7k | 0.0k | +2.2k |
| STRIKE=1 + morning strike on sheep/cow pens (`STRIKE_ANIMALS`, snapshot only) | −1.3k ± 1.8k | −1.7k | −0.4k |

- The race itself works. With ring-1 melons, melon cash is +$2.2k for us and −$3.1k for sub 58.
- But moving the herd out of ring 1 costs 18 wool and 20 eggs, and sub 58's wool, milk and strawberry cash each rise by $2-5k.
- The animal morning strike does sell milk first (sub 58 milk −$1.2k) but loses 11 wool of care.
- Refuted: everything is at noise or negative.

**Mirror decomposition** (`hyb58:D=30` is sub 58 vs sub 58; margins −$0.4k to +$2.2k).

| | sub 58 vs sub 58 | B vs sub 58 |
|---|---|---|
| sub 58's money | $93.8k | **$109.4k** |
| the other seat's money | $94.1k | $81.5k |

The −$27.9k gap splits in two:
- **Own production, −$12.3k.** Our production is $12.3k below sub 58's mirror.
- **Sub 58's windfall, +$15.6k.** Our lower supply of milk (150 vs 192 sold), wool (125 vs 167) and fertilizer (204 vs 334), plus our late melons, raise sub 58's prices: milk $95 vs $71, wool $143 vs $124, fertilizer $44 vs $36, melon $232 vs $199.

**Handover: farm.py runs sub 58's own farm** (`tools/e2e.py` `hybNN:D=d;<switches>`: the sub NN agent plays days 0..d−1, farm.py from day d; `Farm.takeover()` drops past plan events, counts bought quadrants as done land events, and reacts only to new shops; `h1.jsonl`, `h2.jsonl`).

| handover day | margin | per day |
|---|---|---|
| 12 | −16.0k ± 2.3k | −0.9k |
| 18 | −12.3k ± 2.3k | −1.0k |
| 24 | −7.1k ± 1.5k | −1.2k |
| 12 + PUMP | −25.8k | |
| 12 + PUMP + FEED_SKIP=0 | −32.0k | |
| 12 + PUMP + FEED_SKIP=0 + FERT_SELL_UNTIL=30 (+ CARROT_FRAC=0.5) | −43.3k (−43.4k) | |

- On the identical farm, farm.py's executor and market layer lose about **$1k a day** from any handover day, and 0/8 games are won.
- Days 24-29: carrots −$3.5k (the tape plants carrots, our filler plants wheat), wool −$1.0k, wheat −$0.9k, milk −$0.6k.
- Day 12 on: wheat trading −$4.1k, fertilizer −$1.6k, wool −$1.5k, carrots −$1.4k, and sub 58 gains +$3.5k wool and +$3.0k milk.
- Switching farm.py to sub 58's mechanisms (pump port, full feeding, selling all fertilizer) makes the handover far worse. farm.py's versions of them cost labor or crop yield, so they are not what sub 58 does.

**Answer.** No plan run by farm.py beats sub 58:
- The plan is not the gap. Handed sub 58's own day-12 farm, farm.py still loses $16k.
- §11 showed that even a perfect executor with free hires reaches only parity.
- To beat sub 58, sub 52 would need an executor and market layer better than a tape per day of play, and none of the ~40 executor levers tried in §6-§15 got there.
- The measured ways past sub 58 are in the tape lineage: sub 66 wins 62.5% (fast-sim, +$136 a game). Sub 52 stays a research track.

### 15.1 Levers on sub 58's own executor (2026-09-27, later)

Since farm.py's executor is the gap, I tested the §15 levers on sub 58 itself: can a sub 58 variant beat sub 58? Same 8 worlds, seat 0. The reference is the mirror, sub 58 vs sub 58: margins −$0.4k to +$2.2k.

- **Melon strike on the tape's units** (`src/mstrike.py`; e2e agent `mst58[:CHAIN=k;UNTIL=h]`): the layer takes over the nearest units on the ripe day.
  - The tape does not recover: −$20.3k (1 melon per unit), −$5.2k (2), −$27.3k (until hour 9).
  - The race is already nearly won by the tape itself. Its day-10 crews go almost straight to the melons: harvests at hours 5-9, 0-3 PASS turns of slack, first sales at hour 8.
  - The melon tiles are 3-5 steps from the shed, and hands act only from hour 1, so nothing can deliver much earlier.
  - Extra hands cannot help either: the tape hires 2 more hands at hour 1, so extras hired at hour 0 would shift its unit indices, and extras hired later arrive after hour 9.
- **Pump off or capped** (`build/np`, `pm30`, `pm60`; e2e agent `b52/<name>`): −$566 ± 243 (1/8), −$8 (4/8), +$302 (5/8). Neutral.
  - The p6 "+$12k premium when sub 58 stops pumping" was an effect of our pump. Sub 58's own pump is not a cost to it.

**Verdict:** no lever tested here moves a sub 58 mirror by more than a few hundred dollars. Sub 52 (farm.py) loses about $1k a day on sub 58's own farm. The only measured way past sub 58 remains the tape lineage's small mirror edges: sub 66, 62.5%, +$136 a game.

### 15.2 Stacking vs sub 58, and the DSM bench (2026-09-27, later)

**Stacking** (24 fresh CRN worlds 8800001+, seat 0; `validation/e2e/n2.jsonl`; builds in `build/`, e2e agent `b52/<name>`, gauntlet name `s52_<name>`):

| vs sub 58 | margin | wins | Δ vs sub 66 |
|---|---|---|---|
| sub 66 (`build/s66`) | +$562 ± 194 | 20/24 | |
| sub 58 with pump cap 60 (`build/pm60`) | +$300 ± 80 | 20/24 | −$263 |
| sub 58 with pump cap 30 (`build/pm30`) | +$92 ± 87 | 16/24 | −$470 |
| sub 66 + pump cap 60 (`build/s66pm60`) | +$475 ± 204 | 20/24 | −$87 ± 20 |

The pump cap is a real mirror edge on sub 58, but it does not stack on sub 66. Sub 66 stays the best build against sub 58.

**DSM bench** (`tools/dsmbench.py`): the DSM proxy pdF24 (DSM's own tape + feed guard) plays each agent in 100 recorded DSM worlds, shops 1-6 pinned as in sub 59's K=6 run.

| agent | margin vs DSM | wins |
|---|---|---|
| sub 58 (xtb_ridge4) | −$10.90k ± 1.30k | 4/100 |
| sub 66 | −$10.63k ± 1.32k | 5/100 |
| pump cap 60 | −$10.78k ± 1.33k | 5/100 |

- By yarn world (sub 66): no yarn store −$8.3k (38 worlds); yarn in shops 4-6 only −$11.3k; in shops 1-3 only −$10.9k; in both −$14.4k.
- Mean money: DSM $109.0k, sub 66 $98.4k.
- Mirror edges are worth hundreds of dollars and DSM's lead is $11k, so no layer closes it. DSM's gap is its farm: more strawberries by day 10, more geese, and herd reactions to the shops. That needs a new plan-and-executor stack; §10-15 show farm.py is not it.

### 15.3 Gold-medal check and the step-1 squeeze (2026-09-27, evening)

- **Leaderboard:** 10,085 teams, so gold means the top 30, about 2795. Our team is 210th at 2491.6.
- **Sub 66 on the ladder:** 41-8 after 49 games (`runs/ladder66/index.json`, `tools/pull_ladder.py`). Its opponents are 2350-2500 teams, and its wins are clone-mirror margins.
- **Newer public notebooks** (pulled to `other_people/new0927`; not run: running new external code needs the user's permission). They report 2749-2842 live with V4x-lineage bases plus market micro-races: a 10-unit opening round trip, a step-1 wheat squeeze and sale-race layers.
- **Squeeze on sub 66** (`build/s66sq30`, `build/s66sq90`; 10 CRN worlds × 6 rivals, seat 0; `validation/e2e/q1.jsonl`):
  - sq30: exactly $0 against every rival.
  - sq90: −$23k against every rival. Our line leaves step 1 at $1,042, next to the $1,034 hire threshold, so the round trip's rounding loss starves the opening.
  - Refuted for our line.
- **Build trap:** a layer appended to a tape build must `del agent` before redefining it. Otherwise the loader's "last callable" is the old agent, and the layer silently does nothing.
- **Public agents run with the user's permission** (`other_people/new0927`, registered as `n27_*` in submission_53's gauntlet).
  - DSM bench:

    | agent | margin vs DSM | vs sub 66 |
    |---|---|---|
    | sub 66 | −$10.6k | |
    | demand-preserving / ttv1 (same agent) | −$11.7k | −$1.1k |
    | frontier | −$12.6k | −$2.0k |
    | 2900 meta reflex | −$13.3k | −$2.7k |
    | melon squeeze | −$14.2k | −$3.6k |
    | MarketShock (`n27_a`) | −$156k | its builder failed (`MODE` undefined), so the build is broken |

  - Head-to-head (`validation/pub1.jsonl`, 12 seeds × both seats): sub 66 goes 89/96 (+$1.8k): demand 23/24, meta reflex 23/24, frontier 19/24, melon 24/24.
  - Their 2749-2842 ratings are from earlier ladder states. None is a stronger base than sub 66, so the public-base route to gold is closed too.
