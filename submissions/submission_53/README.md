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

## Ladder audit, 2026-09-25 (115 sub 53 ladder games, 2582 rating)

Record 84-30 against other teams, plus 1 game vs our own sub. 22 of the 30 losses are by less than $1.1k, against opponents who play our route (same land days, same production).

- **Opponent identity.**
  - Found by re-feeding the opponent's observations to public agents and taking the longest exact action prefix (`runs/ident_sub53lad.jsonl`).
  - Exact cha22 12 games (6-6); cha22 forks 15, herd_safe and forks 13, v57 forks 8, harvest_ledger and forks 9.
  - 49 opponents are unidentified private agents (39-10).
- **Vs clones the loss is sale price, not production.** Units, hires and animals are identical.
  - Milk is front-run late: from day 22 the rival sells first 2.5× as often.
  - Vs exact cha22: milk −$513/game, wool −$529.
- **The gate armed in 82 of 114 games**, re-fed exactly through `dist/main.py`.
  - The re-feed matches the recorded actions in 111 of 114 games; the other 3 differ by one action at step 623.

**Ladder bench** (`tools/ladder_bench.py`): replay files carry `info.seed`, and `seed=info.seed` reproduces a ladder game exactly (17/17 exact-opponent worlds reproduced to the dollar). It replays the 63 identified ladder worlds, both seats, with `gauntlet_fast.py --jobs`.

| paired, same games | ladder worlds (126) | gauntlet 9200001+ (192) |
|---|---|---|
| nr4 vs sub53 | margin **+$117 ± 27**, own +$73 | (holdout h1: +$111 ± 17) |
| nr4m (milk in the armed dump) vs nr4 | +$53 ± 50, own −$149 | −$72 ± 19 |
| so_s / so_r (SELL slot order, `src/so_layer.py`) vs nr4 | −$211 / −$191 | −$246 / −$229 |

Only nr4 survives. Slot order: the engine settles orders slot by slot, but same-slot ties outnumber contested slots about 8:1, so any reorder breaks ties against us.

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
