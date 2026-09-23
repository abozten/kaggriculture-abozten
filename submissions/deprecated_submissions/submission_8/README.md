# Submission 8 — stored-route agent with a price-aware market overlay

## Provenance (read this first)

The base agent is **not ours**. It is the runtime archive embedded in the public
notebook `market-smart-farming-kaggriculture.ipynb` (variant
`r31_selective_capacity_targeted_terminal_1327`), extracted verbatim from its
`ARCHIVE_B64` cell. Seven of the eight runtime files are byte-identical to that
archive. Confirm before submitting that reusing it is acceptable under the
competition rules and the notebook's licence, and attribute it accordingly.

Our contribution is one new module, `market_overlay.py`, and the ~30 lines in
`router_parent.py` that call it.

| file | origin |
| --- | --- |
| `actions.json`, `main.py`, `policy.py`, `settings.json`, `terminal_planner.py`, `unit_model.py` | unmodified from the notebook archive |
| `router_parent.py` | notebook archive + overlay hook |
| `market_overlay.py` | new |

## Why the base agent was adopted

Measured over 10 seeds, both seats, 720 steps:

| matchup | result |
| --- | --- |
| MSF vs submission_7 | **20/20 wins**, median $138,028 vs $39,194 |
| MSF vs starter | median $174,820 |
| submission_7 vs starter | median $113,161 |

The notebook agent beats submission 7 outright and by a wide margin, so
submission 8 is built on it rather than on submission 7.

## What the base agent is, and where it is soft

Thirteen complete 719-turn action tapes. A router picks one at step 144 from the
two publicly visible town shops, everything converges to tape 2 at step 648, and
a search-based terminal planner reworks steps 712–718. Between those points the
agent is **open loop**: it sells on a fixed clock and cannot see the price.

That matters because the shared market is a per-product pool with a very small
buffer. From the engine's own parameters, WOOL prices to the $1 floor about 58
net units above `I0` and MILK about 76, while the town only drains a few units
every four steps. Tracing a mirror game shows the consequence: MILK, WOOL and
FERTILIZER sit pinned at **$1** for the last ~200 steps while both tapes keep
dumping into the floor, and the periodic recoveries (WOOL 5 → 61 → 5 → 77) are
sold straight through.

## What the overlay does

`market_overlay.py` leaves the production plan, the weed repairs and the terminal
machinery untouched. It only adds sell orders, in free slots, for stock already
sitting in the shed:

1. **Harvest** — sell surplus into a live price rather than waiting for the
   tape's clock, but only above 40% of the item's base price.
2. **Front-run** — both farms route off the same public shop draw, so an
   opponent on this same route is on this same tape, and after step 648 every
   route converges. The next 4 steps of opponent supply are therefore readable;
   for an item about to be flooded the price we will accept drops to 5% of base.
3. **Glut gate** — do nothing while supply is still below `I0`. If the item is
   scarce and nothing is inbound, the tape's own schedule will get as good a
   price as we would.

Steps 701+ are left entirely alone, because the terminal planner's guards expect
the route's own stock-clearing orders.

## Result

Packaged archive vs the unmodified base agent, 28 seeds, both seats:

```
seeds won        : 21/28  (75%)
paired mean delta: $+1,259
paired median    : $+1,428
best / worst     : $+4,363 / $-2,424
one-sided binomial p = 0.0063
```

Each seed is played in both seats and the two averaged. The seats usually
produce identical episodes -- they agreed on 27 of these 28 seeds -- but not
always, and on seed 6500 they disagreed enough to flip the winner, so neither
seat is trustworthy on its own. Counted as individual seat-games the record is
41/56 (73%).

It is a real edge but a small one — about **1.3%**. The mirror is a symmetric
common-pool standoff and market re-timing alone cannot do much better; a larger
gain would need a different production plan, which means redoing the offline
tape search.

No regression against other opponents:

| matchup | submission_8 | base agent |
| --- | --- | --- |
| vs starter (10 seeds) | median $173,160 | median $174,820 |
| vs submission_7 (6 seeds) | median $164,276 | median $165,991 |

## Two levers that were tried and rejected

Both were measured, both lost, and both are deliberately absent from the code:

- **Holding stock back off the $1 floor** (−$2,437/seed). Restraint props the
  price up and a fixed-clock opponent harvests it. Selling at $1 is also never
  worse than not selling: the engine pays the $1 and, at the floor, does *not*
  add the unit to supply.
- **Re-ranking the market order slots** (−$5,166/seed, and −$1,782 even when
  permuted only across slots sells already occupy). The tapes buy stock into the
  shed and sell it later in the same turn; hoisting a sell above its `BUY_PRODUCT`
  sells goods the farm does not yet hold.

## Hardening

- **Self-calibration.** `marketParams` is a configuration override, so the
  pricing curve is not guaranteed. Once per game the overlay reproduces every
  visible quote from the visible supply; on any disagreement it stands down for
  the rest of the episode. Verified: with `{"WOOL": {"base": 400}}` the overlay
  disables itself and the agent returns to exact parity with the base route.
- **Fail-safe.** The overlay is wrapped so that any exception degrades to the
  stored route's own orders. Verified by injecting a raising `harvest`: the
  episode finishes with a score byte-identical to the unmodified agent.
- **Path-safe imports.** Sibling modules load by path under a directory-derived
  module name, so several copies of the agent on `sys.path` cannot collide.
- The overlay is an optimisation, never a dependency.

## Reproduce

```
python eval_sub8.py            # 28-seed paired comparison vs the base agent
python eval_sub8.py harden     # calibration and fail-safe checks
```
