# Submission 53: Sub 50 + price forecast with a racer-gated "sell first" switch

## Why

On 2026-09-24 the top publics `cha22` and `kaggriculture-master-engine-v3` shipped the same
`main.py` (sha `127ed3e6…`, the v9/3 lineage). Locally it plays sub 50's farm exactly: same
production, hires and land days. The games are decided by sale timing. cha22 dumps every premium
lot at the day start and front-runs the lots sub 50's own reservation keeps for later.
Sub 50 won 14 of 32 holdout games against it.

## What

`dist/main.py` = `submission_50/dist/main.py` (unchanged) + `src/px_layer.py`.

- **Price forecast.**
  - Exact book model plus the town-shop drain schedule.
  - Rival hidden stock: harvests read off its public tiles, minus its sales recovered from the book. Misses at most 2% of rival sales.
  - Rival standing yield and scheduled production, forecast to sell at its next day start (or by courier).
- **Gate.**
  - The layer passes sub 50 through unchanged until the rival sells into a book 4 times while we still hold that item, before step 504.
  - cha22 does this 3-12 times by step 480; the herd-safe lineage 2-6 times.
- **Armed.**
  - Sell the whole strawberry and wool stock ahead of the rival's forecast lot.
  - Hold only while no rival lot is due before the planned sale.

## Evidence (paired vs sub 50 on identical games, 0 errors)

Measured on the way (selection seeds):

- Holding to the best price, as a pure own-money rule, lifts the rival more than us: +$202 own, −$776 margin.
- "Sell first" always on beats cha22 but costs the field $44-$496 per opponent. Hence the gate.

Holdout, seeds 8800001+, 16 seeds × 8 opponents × 2 seats, never used for selection:

| | sub 50 | **sub 53** |
|---|---|---|
| total wins | 211/256 | **224/256** |
| vs cha22 | 14/32 | **22/32** (+$508 margin) |
| vs herd_safe / pipe16 / v57 / sub39 / sub50 / pop_robust / wonderful | — | margin within ±$182 of sub 50, wins 32/32/32/28/18/28/32 |

Per-step time is the same as sub 50: median 1.5 ms, max ~94 ms.

## Candidate after submission: `nr4` = sub 53 + night-room guard (`src/nr_layer.py`)

A leak audit of sub 53 (`tools/leaks.py`; exact, with engine hooks) showed 8.3 units/game destroyed by
the end-of-day shed drop. Most of it has one cause: after the wheat pump empties the shed at hour 22,
layers that run after SHEDROOM add hour-23 `BUY_PRODUCT` feed wheat and fertilizer. Those purchases
take the room the units' carried harvest needs at the night drop.

The guard runs outermost at hour 23. When the night total (shed after this step's market plus what
the units carry) would pass 100, it trims those buys, fertilizer first, and re-issues them at hour 0.

| paired vs sub 53, identical games | n | own | margin | wins |
|---|---|---|---|---|
| audit seeds 7300001+ / 7500001+ | 224 | +$107 ± 13 | +$167 ± 20 | 195 → 195 |
| holdout h1, seeds 8800001+ | 256 | +$68 ± 10 | +$111 ± 17 | 224 → 228 |

- The margin is positive against all 8 opponents.
- 208 of the 256 holdout games are unchanged, because the guard only acts in overflow worlds.
- The cleaned build reproduces the holdout exactly: `--parity`, 22/22.

Measured and removed:

| variant | result |
|---|---|
| DROP-and-sell with idle units at the shed | never fired |
| clipping SELL lots at the $1 floor | margin −$177 ± 51 |
| idle units doing CARE / COLLECT_FERTILIZER | margin −$84 ± 15, wins 116 → 109 |

    python tools/build.py nr4                   # -> build/nr4/main.py
    python tools/build.py --dist nr4            # to ship it

## Build / test

    python tools/build.py --dist sub53     # -> dist/main.py + dist/submission.tar.gz
    python -m pytest -q tests/test_sub53.py

## Tools

- `tools/gauntlet_fast.py`: the external gauntlet on the bare official interpreter.
  - Exact: 11/11 parity vs `env.run`, including the `sub53` dist.
  - About 2.5× faster (~69 games/min on 11 workers). Agents are about 7 s of each game.
- `tools/salelog.py`: exact per-unit sale log. `--oracle` gives the hold upper bound.
- `tools/itemdiff.py`: per-item own / rival / margin deltas.
- `tools/probe_gate.py`: calibrates the gate.
- `tools/pxdebug.py`, `tools/fcacc.py`: decision traces and forecast accuracy.
- `tools/leaks.py`, `tools/leaks_report.py`, `tools/leaks_paired.py`: leak audit per seat and paired comparison.
  - The audit covers decay, drying, escapes, animal cap, missed care, overflow, $1 sales, harvest yields and idle turns.
- `tools/farmlog.py`, `tools/trace_local.py`: daily and step-level logs of a local game.
- `tools/daylog_replay.py`, `tools/landday.py`, `tools/orders_replay.py`: the same from ladder replays.

Limits: the public agents are a proxy for the ladder.
