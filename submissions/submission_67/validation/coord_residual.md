# Sub67 low-data coordination residual (2026-09-28)

**Status: rejected for promotion.** Frozen `build/v2f/main.py` remains the incumbent. These are closed-loop local games with both agents recomputing actions after every turn. No new DSM training data or Kaggle upload was used.

The clone's unit head chooses each unit from the start-of-turn observation. When several units share a tile, they can all choose to collect its one fertilizer or perform another already-consumed action. The previously implemented `COORD` option tracks tile changes while deciding later units. A narrower `FERT_COORD` option added here only prevents a later unit from choosing `COLLECT_FERTILIZER` after an earlier unit on that tile chose it. Both options are off by default. Both variants use v2 weights, style 14, the original legal mask, and original v2 market thresholds.

| Variant | Seed block | Wins against frozen v2f | Mean margin | Approx. 95% interval across seed means |
|---|---|---:|---:|---:|
| Full `COORD` | 12 seeds, both seats | 10/24 | -$182 | -$1,686 to +$1,322 |
| Fertilizer-only `FERT_COORD` | 12 seeds, both seats | 12/24 | +$550 | -$681 to +$1,782 |
| Fertilizer-only `FERT_COORD` | 12 disjoint seeds, both seats | 11/24 | +$181 | -$1,827 to +$2,188 |

The fertilizer-only rule was selected after the full coordination screen, so the disjoint block matters most. Across both blocks it won 23/48 cells, 11/24 seed pairs, with mean +$365 and approximate 95% interval -$720 to +$1,451. This is no demonstrated win-rate improvement. The first gate failed, so neither candidate was screened against old submissions or current ladder opponents.

`serial_bgauntlet.py` evaluates the packaged agents with the game's official interpreter and GPU inference, with both agents reacting to each other's changed actions. It also avoids the `WinError 5` multiprocessing pipe failure in this workspace. There were no game errors. A rebuilt v2 control against frozen v2f reproduced a frozen-v2f self-play game's final cash exactly in both seats on seed `24681357` (`[108215, 108185]`).

Evidence: `v2coord_vs_v2f_12.jsonl`, `v2fert_vs_v2f_12.jsonl`, `v2fert_vs_v2f_holdout12.jsonl`, `v2control_vs_v2f_smoke.jsonl`, and `v2f_self_smoke.jsonl` in this directory. The narrow experimental build is `build/v2fert/main.py`. Recorded opponent tapes and one-turn counterfactual scores were not used for the win/loss claims.

Reproduce the narrow variant and both seed blocks:

```powershell
python submissions/submission_67/tools/build.py v2fert v2 14 1 1 0 1
python submissions/submission_67/tools/serial_bgauntlet.py submissions/submission_67/validation/v2fert_vs_v2f_12.jsonl s67_v2fert s67_v2f 12 24681357
python submissions/submission_67/tools/serial_bgauntlet.py submissions/submission_67/validation/v2fert_vs_v2f_holdout12.jsonl s67_v2fert s67_v2f 12 48577531
```
