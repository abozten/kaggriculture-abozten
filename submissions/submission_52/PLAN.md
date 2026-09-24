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
