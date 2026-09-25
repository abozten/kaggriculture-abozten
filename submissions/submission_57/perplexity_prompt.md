I need research help with a Kaggle simulation competition, **Kaggriculture** (kaggle-environments 1.32.7). Please look for techniques, papers, public notebooks or forum posts that could close the gap described below. **Do not suggest anything on the "already tried" list.** Each of those was measured and refuted, or is already in our agent.

## The game

**Board, units and timing**
- Two players each farm a 10×10 grid made of four 5×5 quadrants. NW is owned at the start; NE, SW and SE cost $1k, $2k and $4k.
- The season is 30 days × 24 turns.
- Each player has a farmer plus hired hands. The n-th hire of a day costs fib(n): 1, 1, 2, 3, 5, …, so the 12th hire costs $144 and the 13th $233.
- Hands vanish at the end of each day. Everyone respawns at the central shed, and everything units carry is dropped into the shed then.
- Units move 1 tile per turn or do 1 op per turn. Ops include PLANT, WATER, HARVEST, FEED, CARE, COLLECT_FERTILIZER, DIG, PICKUP/PLACE/DROP at the shed, and BUILD.

**Crops**
- Wheat, carrot and melon are one-time crops: watering in the bonus window adds yield.
- Tomato and strawberry are ongoing: tomato produces 4 times on days 8–11; strawberry 4 times every other day from day 10.
- A plant that goes 2 days unwatered becomes a weed.

**Animals**
- Goose gives eggs daily, cow gives milk every 2 days, sheep gives wool every 3 days.
- They eat 1 wheat per day and escape after 2 unfed days.
- CARE on a fed day adds +1 unit to the next production.

**Market**
- A shared dynamic market: price is a function of market inventory around I0, with steep glut curves for strawberry, melon, milk and wool.
- Up to 10 orders per turn. Orders settle in per-unit lockstep between the two players, so equal-timed lots split the book.
- The town drains demand every 4 turns. A shop is drawn every 3 days with replacement, up to 8. Each shop demands specific items; YARN_STORE is the only wool buyer.
- Fertilizer has no drain: every unit sold lowers its price $0.2 permanently for both players.
- Score = final money. Rating is TrueSkill-like on 1v1 games.

## Our agent and the field

- Our agent (about 2570 rating) is an open-loop **action-tape replayer**: 41 precomputed 720-step tapes, chosen by the first 2 shop draws, wrapped in reactive layers:
  - weed repair, hand alignment and budget guards;
  - a wheat buy/sell "pump" timed to town drains;
  - a price forecaster with rival hidden-stock tracking and a racer-gated sell-first dump;
  - a night shed-overflow guard.
- **Every public agent shares this tape lineage and caps at about 2710.** Everything above is private closed-loop code (the top teams run ~2900).
- Against same-tape clones, most games are ties decided by a few hundred dollars. Our median margin is +$0.5k.

## What we measured about the gap

**Same-world test**
- Ladder replays reproduce exactly from the seed.
- Top teams beat the same clone opponent by **+$22.5k per game** in the same worlds; we beat it by +$0.3k.
- The gap is +$13.4k in the top team's own money and −$8.7k in the clone's money.
- By item, shop-controlled: eggs, tomato, strawberry and carrot production; wool, milk and strawberry sale timing.

**Delivery timing**
- Top teams deliver harvests to the shed as they go and sell right after town drains.
- Our tape (and the clones) carry premium goods 6–10 turns and often until the night drop, so every lot ties.
- Engine-patched upper bound, our harvests go straight to the shed: **+$5.2k margin, own money flat**.
- Free delivery only when a unit already stands on the shed: +$0.5k.

**Labor**
- The tape is saturated. From day 11, 11–12 units (275 unit-turns/day) spend 53% of turns on ops, 43% moving, 4% on PASS and under 1% on no-ops.
- 70% of unit-days work until the last turn of the day.
- Moves per op are 0.80. The top teams run 0.60 ops per unit-turn and 0.66 moves per op.
- Optimal re-ordering of each unit-day's own stops would save only about 11% of moves.

**Mirror-supply externality**
- In mirror games any cut in our supply raises the rival's price more than it helps us.
- Levers must be scored on **margin** (our money − rival money), not our own money.

## Already tried and refuted: do not suggest

**Market and sales layers**
- Sale-horizon and lead tuning, and a reactive rival-lead rule. These are already in the agent.
- An RL-trained per-item sale-horizon table, which has converged.
- Holding premium stock for better prices: helps the rival, −$0.8k margin.
- Sale pacing in small lots: −$3.6k to −$5.2k.
- SELL order-slot reordering: −$200.
- Clipping $1 floor-price lots: −$177.
- Adding milk to the armed dump.
- Fertilizer sale lead.
- DROP-and-sell with idle units.
- Terminal liquidation ramps.
- Eleven other overlay knobs (frontrun, glut rules, idle salvage, shed-overflow relief, SALE_HORIZON). All neutral or negative.

**Openings**
- Opening wheat-wash variants. The anti-starvation opening is already in the agent.

**Herd and route choices**
- Route re-selection and forcing other tapes. All 41 tapes plant the same crops and differ only in the goose/sheep/cow mix.
- Herd swaps: cow→goose −$1.6k margin; goose→cow/sheep −$1.1k.
- Skipping animal buys when no shop demands the product: −$1.1k to −$4.6k margin.
- Retiring animals by letting them escape once their price floors: −$0.5k to −$4.9k.

**Crop and land add-ons on the tape**
- A tomato crew.
- A goose annex on wheat tiles: about −$3k.
- An SE goose ranch: about −$4.5k.
- Early SW land funded by deferring sheep: infeasible on cash.
- Pre-planting SW.

**Delivery and labor add-ons on the tape**
- Drop-detour for carrying units, with queued command replay: +$105 ± 85, and ungated it loses feeds.
- An extra courier hand that harvests pastures at dawn: −$0.1k to −$1.8k, because the true hire cost is fib(total daily hires), $377–987.
- PLACE when on a shed tile, with lag absorption: −$52 to −$870.
- Idle units doing CARE or COLLECT_FERTILIZER: −$84.
- Hire trimming: every hand is busy.

**Replacing the tape**
- Open-loop replay of a top team's tapes: about −$40k. Worlds diverge, and cash starves early.
- Our own closed-loop planner:
  - a daily VRP with regret insertion, 2-opt/or-opt and cash forecasting, plus alternate-day feeding;
  - it reaches 0.50 ops per unit-turn but still loses **−$42k margin** to the tape clone end to end.
  - A fixed consensus plan costs −$16.8k vs each team's own plan.
  - A shop-matched plan chooser was noise.
- Learned "event skills" from top-team replays: codes not executable.
- PPO over macro options on an exact C++ engine port: drifted, and found nothing beyond the existing options.

## What I want from you

1. **Methods to synthesize a new open-loop tape offline** that delivers premium harvests as it goes and uses labor more efficiently than a hand-tuned tape. Concretely, multi-agent scheduling with pickup-and-delivery under a hard turns-per-day budget and daily unit reset. For example: CP-SAT/MILP formulations, large-neighbourhood search, or column generation for multi-vehicle routing with time windows and precedence (pick up wheat before FEED, harvest before PLACE). Include how others validate such plans against an exact simulator.
2. **Farm layout design** that puts premium sources on the paths units already walk to the shed. For example: facility layout or "forward-picking" warehouse slotting ideas, and how top Kaggriculture teams lay out coops, pastures and strawberries.
3. **Market strategy in a two-player shared-price game** where both players have near-identical production. Theory on timing competition, Bertrand/Cournot with inventory, or "first-mover at a replenishment event" that beats a mirror opponent on margin rather than own profit.
4. **Any public Kaggriculture material** (Kaggle discussion threads, notebooks, write-ups dated 2026) describing how the top ~2900 teams structure their controllers: day planning, hire counts, tomato/egg programs, early land purchases, delivery/sell cadence.

For each idea give:
- the mechanism;
- why it would beat a tape clone on **margin**, not just own money;
- an estimated size;
- the implementation effort;
- sources with links.

Rank the ideas by expected margin per week of work. Flag anything that is a variant of the tried list, and don't count those.
