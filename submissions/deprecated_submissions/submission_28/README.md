# Submission 28: counter wheat cycles and recover missed production

Built from submission 27 after it reached 2462.6 Elo: 107 completed rated games,
67 wins and 40 losses. The latest day's record was 28/56. All 107 recorded
margins reproduce exactly in the local C++ engine.

**The requested 90% live win rate is not achieved or claimed.** This release
improves the recent losses and strongly beats our latest archived agents in
fresh closed-loop tests. It still loses some games.

## Changes

- Observe the public wheat inventory across a town tick and its following
  turn, subtracting our own trades and known town demand. Require two observed
  buy/sell cycles before moving our pump orders to the front. This counters
  the old agents' late-slot wheat trades without applying that ordering to
  every opponent. Begin ordinary pumping at step 144 with the existing
  $3,000 cash reserve and ten-slot storage buffer.
- Extend demand-aware carrots to short wheat cycles from day 18. The fixed
  route must schedule harvest two or three days after planting, carrot price
  must exceed 1.5 times wheat price, and seeds must already be available.
  Preserve movement and watering; account for and sell the extra carrots.
- Repair a missing coop/pasture when a worker is carrying the animal intended
  for that site. Build first, then place during a subsequent ineffective
  action at the same site and on the same day. A weed-blocked pasture at step
  33 previously caused the cow placement at step 69 to fail for the entire
  season; seed 23000082, seat 1, exercises this repair.
- Merge duplicate sales of the same product unless a buy of that product
  intervenes. This saves market order slots and improves sale priority.

The opening cash guard, native router, learned policy, original goose
substitution, terminal carrots and full-nest recovery remain part of the agent.
The new layer uses public observations and our own private inventory only.

## Results

Fresh closed-loop tests use seeds 41000000–41004999 in both seats. The actual
opponent policies react to the candidate throughout each game. Ties are not wins.

| Opponent | Games | Wins | Win rate |
|---|---:|---:|---:|
| Submission 24 | 10,000 | 9,861 | 98.61% |
| Submission 25 | 10,000 | 9,851 | 98.51% |
| Submission 26 | 10,000 | 9,990 | 99.90% |
| Submission 27 | 10,000 | 9,990 | 99.90% |

| Recorded field | Submission 27 | Submission 28 |
|---|---:|---:|
| Its 107 new live games | 67 wins | 76 wins |
| Fresh chronological confirmation set, 100 games | 63 wins | 77 wins |

On the 107 live games, nine losses become wins and no previous win is lost.
On confirmation, sixteen losses become wins and two previous wins are lost.
The confirmation set was kept out of candidate selection; submission 26's
original result reproduces exactly on all 100 games. Recorded opponents cannot
adapt, so these field results are supporting evidence rather than a live rating
prediction. The live sample also includes low-rated opponents during warmup.

The official Kaggle Python environment was also used against every locally
available older submission, in both seats. Submission 17 has no local source
archive and cannot be included. Detailed counts, errors and additional seeds
are recorded in `validation.json` and the append-only gate logs.
The completed official-engine record is **84 wins from 84 games**, with no
agent errors: one paired seed across all 26 available archives, plus two more
paired seeds against submissions 20–27. This is coverage testing, not a
statistical guarantee of beating every old agent on every seed.

Python/C++ parity traces cover both seats, the failed pasture repair, rival
pump detection, short-cycle carrots, terminal carrots and ordinary non-pumping
opponents. Both action parity and environment parity are required before upload.
All four new traces pass both gates with zero action mismatches and exact
money/market state. All 34 archived submission-25 environment checks also pass.

## Build and evidence

- Reviewable implementation: `league_harness/advance_layer.py`.
- Builder: `python league_harness/build_advance.py`.
- Exact-engine candidate data: `rl/engine/data/sub28.txt`.
- Per-game closed-loop results: `league_harness/winrate_release_sub24.csv`
  through `winrate_release_sub27.csv`.
- Live results: `league_harness/winrate_sub27_live.csv`.
- Confirmation: `league_harness/winrate_confirmation_results.csv`.
- Official games: `league_harness/legacy_gate_28.jsonl` and
  `legacy_gate_28_extra.jsonl`; each game starts in a fresh interpreter to avoid
  helper-module collisions between archived agents.
- Summary: `python league_harness/release_summary.py`.

Rejected experiments include unconditional front-slot pumping, extra idle
fertilizer collection, broad feed/sale-policy changes, and harvesting every
full animal pen. Some beat an isolated benchmark but regressed other opponents.
