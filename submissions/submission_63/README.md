# Sub 63: end-game options (days 18-29) and a day-18 chooser

Status: **submitted** 2026-09-26 21:32 UTC as Kaggle ref `56589341`. `dist/main.py` (sha256 `d50fe40abd985dea…`, plus `dist/submission.tar.gz`) is sub 62 plus the `fr4` layer: from step 432, sell all remaining milk each turn, but only if sub 62's px layer has counted at least 4 rival front-runs (`_PX_REPORT['fr_n']`) by step 432. The decision is made once, before the parent acts at step 432. The official `env.run` smoke test against cha22 finishes DONE for both seats.

## Question

Clone losses happen late (days 18-29). Can a model trained at day 18 pick among a few end-game options (dump or hold per item, when the last hires stop) and gain margin?

A regressor fit on replays cannot answer this: replays contain only the option we actually played. So every option was played in the same worlds, and the per-world best option bounds any chooser, however it is learned.

## Tools

| tool | what it does |
|---|---|
| `tools/eg_build.py` | option variants of sub 62, active only from step 432: `dS dM dW dE dF dall` (dump item stock every turn), `h01` (move hour-0 premium SELLs to hour 1), `nh28 nh29` (no hires from day 28/29), `gM` (dM while the px racer gate is armed), `fr4` (the candidate) |
| `tools/eg_bench.py` | CRN paired bench, one seat (CRN worlds are seat-symmetric: a seat swap mirrors the money exactly); `ladder` mode plays the 63 real ladder worlds from `submission_58/runs/lb.jsonl`; `report` gives per-option deltas and the per-world oracle |
| `tools/eg_probe.py` | plays base to step 432 and records the px telemetry, shed, prices and market inventory (day-18 features) |

## Results

**Options** (`runs/eg1.jsonl`, 240 worlds: seeds 9960001-048 × cha22, herd_safe, pop_robust, v57, pipe16; base 212/240, +$1,478):

| option | Δ margin | flips |
|---|---|---|
| dE / dS / dF | +$6 / +$5 / 0 | about even |
| dW | −$65 ± 30 | +4/−1 |
| dM | −$103 ± 39 | +7/−10 |
| dall | −$244 ± 46 | +6/−14 |
| h01 | −$769 ± 58 | +4/−55 |
| nh29 (smoke test, 1 world) | −$3.7k | |
| **per-world oracle, best of 8** | **+$327 ± 25** | **+10** |

The ceiling for any day-18 chooser over these options is about $330 a game. The one structure in it is the rival: dM and dall pay against cha22 (+$276 / +$305) and lose against every other lineage.

**Gates** (decision at step 432, scored exactly from the dM and base games, since dM starts at step 432):
- `gM` (live px armed flag), holdout (`runs/eg2.jsonl`: 400 worlds, seeds 9970001-040 × 10 lineages): −$23 ± 20, flips +13/−7. Ladder: +$67 ± 60. The armed flag also fires against herd_safe, shepherds, sub50 and pipe16, where the dump loses.
- **fr_n ≥ T at step 432**, T chosen on eg1 only (T=4: +$54 ± 14, flips +4/−1), then scored:

| bench | gate on | Δ margin per game | on gated worlds | flips |
|---|---|---|---|---|
| holdout, predicted from dM/base | 63/400 | +$20 ± 10 | +$126 | +5/−2 |
| holdout, real fr4 build, 370 deterministic worlds | | +$18 ± 10 | | +3/−2 |
| ladder worlds (real engine), real fr4 build, parity 63/63 | 20/63 | +$72 ± 44 | +$225 | +1/−0 |

  It fires mostly against cha22/evgen, then hybrid59 and harvest_ledger.

**Non-determinism.** Three holdout seeds (9970004/028/038) do not reproduce base itself: re-runs differ by up to $2.4k of margin. Sub 58's agent has a wall-clock-dependent component that changes a few worlds under load. The real fr4 run over all 400 worlds reads +$4 ± 15 because of those seeds; on the other 370 it matches the prediction.

## Conclusion

The late-game lever space is small: a perfect chooser over 8 options is worth about $330 a game, and every single option is at best neutral. The learnable part is the rival: dumping milk after day 18 pays only against cha22-type racers. `fr4` captures about $20-70 a game, positive on the selection bench, the holdout and the ladder worlds, but worth only about one extra win per 100 games.

## Addendum: whole-game sale horizon by rival class (2026-09-27)

Question: is sale timing retrained by RL against today's field worth doing, if conditioned on rival type? Sub 62's RACE reservation is already a per-item horizon (`_V9_ITEM_HZ`, lead + 12 clamped to 44-48, from step 192), the object the sub 21 RL table learned. So the pre-test is: does the best horizon differ by rival class?

`tools/hz_build.py` builds fixed horizons `hz24 hz32 hz60 hz72` and `hzoff` (native 4). `tools/hz_report.py` scores them against eg2's base in the same CRN worlds (`runs/hz1.jsonl`, seeds 9970001-024 × 10 lineages, 230 deterministic worlds).

| variant | Δ margin | flips |
|---|---|---|
| hz24 / hz32 | +$50 ± 32 / −$11 ± 24 | +4/−3, +4/−3 |
| hz60 / hz72 | +$70 ± 22 / +$71 ± 22 | +3/−1 |
| hzoff | −$14 ± 41 | +5/−6 |
| per-world oracle | +$273 ± 28 | |
| **perfect lineage gate** (best variant per lineage) | in-sample +$87 ± 26, **split-half +$38 ± 26** | |

- A per-lineage gate (the finest possible rival type) scores below plain hz72 out of sample. The racers a class detector would find (cha22/evgen) are flat in the horizon (−$54 to +$5).
- The gains sit against herd_safe, shepherds and sub50 (+$150 to +$230), and appear for hz24 and hzoff too. That is a perturbation effect, not a horizon preference.
- hz72 confirmation: holdout seeds 9970025-040 (`runs/hz2.jsonl`, 140 worlds) +$51 ± 26 (+6/−3); ladder worlds (`runs/hzlb.jsonl`, 63) −$4 ± 32.

Verdict: RL sale timing by rival class has no class structure to learn, so don't build it. hz72 alone is worth +$0-50 a game and is flat on real ladder worlds, so it was not added to the candidate.
