# Submission 66 candidate

This packaged agent starts from the frozen Submission 65 build and applies a context-gated RACE reservation policy. Submission 65 remains unchanged.

## Validation

Local fastsim paired games used 16 seeds per block and both seat assignments. The second block was disjoint from the first. Candidate and baseline used the same seed, opponent, and seat in each paired cell.

| Opponent | Sub65 wins / 32 | Candidate wins / 32 | Candidate win rate | Mean paired margin gain |
|---|---:|---:|---:|---:|
| Sub58 | 18 | 20 | 62.5% | +$136 |
| Sub62 | 17 | 19 | 59.4% | +$84 |
| Sub63 | 17 | 19 | 59.4% | +$87 |

Each matchup had four loss-to-win flips and two win-to-loss flips across the pooled blocks. The candidate gained two net wins per matchup. The initial block improved each matchup's win count by two; the holdout block retained Sub65's 10/16 rate in each matchup while improving mean margin.

The candidate replayed all nine pinned loss tapes with margins equal to or above Submission 65's recorded margins. Ghost Rule remained at +$93, exactly matching Submission 65. Shop-pair protection also restored RYUSHI's margin to its Submission 65 value.

The candidate was uploaded as Kaggle submission `56610526` on 2026-09-27. Self-play validation completed with both players `DONE` and no stderr. Its first three public ladder games were wins: +$54,959 vs Oliver Wang, +$51,223 vs Vipeen Kumar, and +$46,627 vs Stitch Clarity. Its submission score reached 913.5 after those games. These opponents were around 665–771 in the contemporaneous leaderboard snapshots, so this is an early low-rating result, not evidence of performance against top-ranked agents. The team leaderboard was rank 193 at 2506.5 in the 14:15 UTC snapshot because Submission 63 remains the higher-rated active bot.

As a separate current-field tape check, the candidate was replayed against eight recent public games from each active Sub62 and Sub63, with the recorded rival actions held fixed. It tied Sub65's win counts (3/8 and 4/8 respectively); mean margin change was -$99 on the Sub62 tapes and +$6 on the Sub63 tapes. This is a tape diagnostic and does not replace closed-loop ladder games.

## Evidence files

- `runs/h2h_race48_context_train_8seed.jsonl`
- `runs/h2h_race48_context_holdout_8seed.jsonl`
- `runs/h2h_sub65_baseline_holdout_8seed.jsonl`
- `runs/clone_loss_race48_context_final.jsonl`
- `runs/current_ladder/submission66_vs_sub65_latest_ladder.jsonl`
- `runs/current_ladder/replays/episode-114201244-replay.json`
- `runs/current_ladder/replays/episode-114202768-replay.json`
- `runs/current_ladder/replays/episode-114204112-replay.json`
- `runs/current_ladder/replays/episode-114200715-replay.json`

The standalone Kaggle agent is `dist/main.py`.
