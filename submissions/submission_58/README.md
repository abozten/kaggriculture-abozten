# Submission 58: route choice by world (ridge route table)

Status: **submitted** as Kaggle submission `56560762` on 2026-09-25; public score `2572.7` when checked on 2026-09-26. See [the official loss audit](AUDIT_2026-09-26.md) for the 130 pulled episodes (including one validation episode) and an isolated experimental repair.

`dist/main.py` (sha256 `9344a678f06e0270…`) is sub 54's `dist/main.py` with two changes:
1. **Route table.** At step 144 (day 6), 29 of the 64 first-two-shop pairs switch to a different route tape (`runs/ridge4.json`). The other 35 pairs, including every yarn pair, keep sub 54's choice.
2. **Speed patch** (`tools/speed_patch.py`). It does not change play: 16/16 games are identical to the unpatched build.

The official `env.run` smoke test against cha22 finishes with both seats DONE.

## Question

Can we choose the route per seed better, using other people's plans?

- **The seed is hidden.** `resolve_episode_seed` clears it from the configuration. By day 6 the shops and weeds reveal only about 11 of its 31 bits, so the agent can act only on what the seed has shown: the first two shops at step 144.
- **Other people's plans hold no new tapes.** `tools/tape_pool.py` pooled every public agent in `other_people/`: all 18 carry the same 38 distinct tapes we do.
  - 16 agents, including cha22, herd_safe, pop_robust and v57, use our exact route table, so the field plays our route in every world.
  - Only ahmetberat (older, route 0 almost everywhere) and v47/v50 (different yarn routes) differ.
- **What remains is the choice of tape per world.**

## Method

**Common random numbers** (`tools/rg.py`, evaluation only):
- In the real engine, weed spawns and shop draws share one daily RNG. Any change in empty tiles redraws every later shop, and each shop is worth $3k–17k.
- The patch gives weeds their own stream per (day, farm), so a seed's shop sequence and weeds are identical whatever we play. Shops are still uniform draws and weeds still Bernoulli(0.005), so expectations are unchanged.
- Check: 0 of 192 worlds had different shop lists across the 39 variants.

**Main run** (`runs/e1.jsonl`, `tools/e1_analyze.py`):
- Every one of the 38 tapes forced from step 144, plus our table (`build.py rf<ID>`).
- 48 seeds × {cha22, herd_safe, pop_robust, v57}, seats alternating: 192 worlds, 7,488 games.
- The weed pairing in this run had a bug: a stream counter was shared across games in a worker. Shops were still paired exactly and weeds are unbiased, but weeds were not paired. It is fixed for all later runs.

| router | margin vs sub 54 table (192 worlds) |
|---|---|
| perfect foresight (best of 38 tapes per world) | +$1,801 ± 121 (ceiling for any seed-based router) |
| in-sample best tape per shop pair | +$1,354 (overfit) |
| CV: best tape per shop pair | +$60 ± 125 |
| CV: one tape for non-yarn pairs (105/107/120) | about +$310 ± 93 in non-yarn worlds (winner's curse, see below) |
| CV: late choice within tapes shared until day 12/21, by 4–7 known shops | no better than the early choice |
| CV: ridge per tape on first-two shop counts (λ=4) | +$452 ± 83 |

- **Tape ranking.** The old V39 tapes (1–12, 109, 126, 128) lose $6k–9k outside yarn worlds. In yarn worlds our route 9 is best, and the next best loses $2.9k.
- **Goose-heavy tapes.** 101/103/104/112/113/116 earn +$2.2k own money but lose about $2k margin on average (the mirror-supply externality). Only some pairs favor them.

## Validation (fresh, paired)

**Fresh seeds** 9820001–064 × 4 opponents × both seats, with fixed pairing (`runs/e2.jsonl`, `tools/paired.py`, n=512):

| table | d margin | d own | wins (base 447) |
|---|---|---|---|
| **ridge4** | **+$68 ± 28** | −$4 ± 17 | 451 |
| route 107 for non-yarn pairs | +$52 ± 35 | −$69 ± 22 | 452 |
| route 105 for non-yarn pairs | +$23 ± 35 | −$86 ± 22 | 444 |
| route 120 for non-yarn pairs | −$67 ± 39 | −$103 ± 24 | 426 |

**Ladder bench**: the 63 real ladder worlds (`submission_53/runs/ladder_worlds.json`), real engine, identified opponents, both seats, n=126 (`runs/lb.jsonl`):

| table | d margin | d own | wins (base 96) |
|---|---|---|---|
| **ridge4** | **+$138 ± 53** | +$17 ± 46 | 102 |
| route 107 for non-yarn pairs | +$121 ± 60 | −$35 ± 51 | 99 |

- The main run's +$310 for a fixed non-yarn tape was mostly winner's curse: 105/106/107/120 are one near-identical draw, picked as the best of 38.
- ridge4 holds out at a small positive: about +$70–140 margin a game, all of it from non-yarn worlds.

## Conclusion

Route choice per world is nearly exhausted for the 38 tapes everyone shares. Even perfect foresight is worth only about $1.8k a game, and what the agent can learn from the first two shops is about $100. Larger gains need new tapes or a closed-loop plan, not a better router.

## Tools

| tool | what it does |
|---|---|
| `tools/tape_pool.py` | pools and dedupes the tapes and route tables of every public agent (`runs/pool.json`) |
| `tools/build.py` | `rf<ID>` forced tape, `tb_<spec>` pair/stage table, `x<name>` plus speed patch |
| `tools/rg.py` | gauntlet with common-random-number shops and weeds; resumable |
| `tools/branch.py` | plays a world's prefix once and forks variants at step `at` (exact namespace cloning; parity 10/10). Pays only for late forks: the 6-day prefix costs 0.4 s, a clone 0.85 s |
| `tools/speed_patch.py` | output-identical windowed rewrite of `_v92_p_forecast` / `_hp_quantity` (about 6% faster) |
| `tools/e1_analyze.py`, `tools/paired.py` | route bounds and cross-validated routers; paired variant deltas |
