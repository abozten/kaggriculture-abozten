# Sub67 frozen-checkpoint ensemble: results

Status: **experimental, not promoted**. The frozen v2f incumbent and the separate PPO run were not changed.

## Method

`ens_market50` averages the v2f and v3f market probabilities and keeps v2f's unit predictions. `ens_full50` averages both market and unit probabilities. Each is a packaged single-file agent built from the frozen checkpoints; see `build_manifest.json` for hashes. This tests a competition write-up's checkpoint-ensemble idea, not a 2026 RL algorithm.

The development and holdout screens played full 720-turn games through the Kaggriculture interpreter. To keep the shop schedule common under a seed, the local screen gave weed spawning a separate per-game random stream. This changes the interpreter's random stream and is a limitation of the screen. All comparisons use the same seed, opponent, and seat, with v2f as baseline. A tie scores half a win. The predeclared advancement gate was positive mean paired margin and nonnegative win-score change. Seed-clustered bootstrap intervals are descriptive, not promotion gates.

| Stage | Candidate | Paired cells | Mean margin delta (coins) | Win-score delta | Seed bootstrap 95% interval (coins) |
| --- | --- | ---: | ---: | ---: | ---: |
| Development, 12 seeds | Market only | 144 | +1,275 | +6.25 points | +24 to +2,540 |
| Development, 12 seeds | Full head | 144 | +1,620 | +4.86 points | +268 to +3,002 |
| Disjoint holdout, 24 seeds | Market only | 288 | +59 | -4.34 points | -704 to +875 |
| Disjoint holdout, 24 seeds | Full head | 288 | +104 | +1.74 points | -989 to +1,163 |

Development covered v2f, v3f, Sub66, Sub58, `pop_robust`, and `cha22` in both seats: 420 distinct games. Holdout used the same opponent set and disjoint seeds: 840 distinct games. Both stages had zero game errors and no missing jobs; all 840 holdout job keys were unique. All policies under each holdout seed saw the same shop schedule in the controlled-RNG screen.

The market-only candidate **failed** the holdout gate because win score fell 4.34 points. Its v3f comparison reversed from +3,201 coins and +29.2 win points in development to -1,366 coins and -29.2 win points in holdout. It is rejected for promotion.

The full-head candidate passed the holdout *point-estimate* gate, but the margin interval includes losses. Against v2f in holdout it gained 622 coins and 12.5 win points. Against v3f it gained 11 coins while losing 2.1 win points. It needed a check using the interpreter's unmodified random stream.

## Unmodified random-stream check

`plain_eval.py` evaluated only the full-head candidate on 12 further disjoint seeds against v2f and v3f, both seats. It completed 84 distinct games, 48 paired cells, with zero errors:

| Candidate | Mean margin delta | Win-score delta | Seed bootstrap 95% interval |
| --- | ---: | ---: | ---: |
| Full head | -8,863 coins | +12.5 points | -29,232 to +2,444 coins |

The interpreter's shared RNG made the shop schedules diverge between policy runs on **all 12 seeds**, so these same-seed margin differences also contain different market events. One seed (`910000001`) contributed a mean -114,352 coins over its four paired cells; excluding it after inspection would be post-hoc, so the reported result retains it. Eight of twelve seeds had positive mean margin deltas. The unmodified check is mixed and does not establish a reliable gain.

## Decision and artifacts

Neither candidate is promoted or uploaded to Kaggle. The full-head ensemble is an interesting local signal but has a small controlled holdout margin, an interval crossing zero, and a negative unmodified mean margin under diverging shop schedules. Further work would need a larger independent evaluation with a fixed exogenous market schedule and an official packaged-agent ladder check before replacing the incumbent.

Raw resumable games and machine-readable summaries are in `eval_run/` and `plain_run/` (locally ignored by Git). `paired_eval.py` and `plain_eval.py` reproduce the screens; `README.md` has commands and environment details. The candidate agents are under `submissions/submission_67/build/ens_market50/` and `ens_full50/`.
