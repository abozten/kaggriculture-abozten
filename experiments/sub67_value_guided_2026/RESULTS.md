# Colab A100 value-guided BC result (2026-09-28)

**Status: experimental, not promoted.** The complete Colab output is `sub67_value_guided_results.zip`. The frozen `submissions/submission_67/build/v2f/main.py` and ongoing PPO run were not changed.

The two runs used the same 1,616 nonzero-seed DSM seat-games: 1,474 fit, 70 threshold calibration, and 72 offline holdout. Both started from the frozen v2 weights and fine-tuned only the market head. The strength-zero run is the control; strength 0.5 applies cross-fitted, clipped value weights (effective range 0.726–1.405).

| Market head epoch | Control held-out NLL | Value-guided held-out NLL | Guided minus control |
| ---: | ---: | ---: | ---: |
| Frozen v2 | 0.077967 | 0.077967 | 0 |
| 1 | 0.060693 | 0.060762 | +0.000069 |
| 2 | 0.060246 | 0.060274 | +0.000028 |
| 3 | **0.060039** | 0.060063 | +0.000023 |

The large reduction relative to frozen v2 is also present in the strength-zero control. Value guidance did not improve the offline imitation metric at any epoch. The small differences do not establish a game-strength difference. The control and guided epoch-3 threshold vectors differ by at most 0.02581; each candidate also recalibrated its thresholds on the 70-game calibration split, so candidate-v2f comparisons include both fine-tuning and calibration.

All six packaged `main.py` files parsed, and the result ZIP passed its CRC check. The value-guided arm had no offline evidence to prioritize it over the control.

## Six-core Linode paired game screen

On 2026-09-28, the Ubuntu CPU machine ran the packaged NumPy agents with `kaggle-environments==1.32.7` and the official Kaggriculture interpreter. The frozen v2f mirror smoke game reproduced its local final money exactly: `[108215, 108185]`. The development screen completed **420 distinct games, zero game errors**: 12 new seeds, both seats, frozen v2f and both candidates against v2f, v3f, Sub66, Sub58, `pop_robust`, and `cha22`. Each candidate has 144 matched seed/seat/opponent comparisons to v2f. Win score counts a tie as 0.5.

| Candidate | Mean paired margin change | Seed bootstrap 95% interval | Win score change | Favorable / adverse outcome flips |
| --- | ---: | ---: | ---: | ---: |
| Strength 0 control | +340 | -1,171 to +1,945 | -0.7 percentage points | 12 / 14 |
| Strength 0.5 value guided | +617 | -854 to +2,433 | -6.25 percentage points | 6 / 22 |

Against the frozen v2f directly, the control scored 41.7% and value guidance 25.0%, versus the v2f mirror's 50.0%. Both candidates and v2f won every game against Sub66, Sub58, `pop_robust`, and `cha22`; their margin changes against those opponents did not improve win score. Against v3f, the control scored 58.3% versus v2f's 54.2%, and value guidance scored 41.7%.

The predefined holdout gate required positive mean paired margin **and** nonnegative win score change. Both candidates failed the win condition, so the disjoint 24-seed holdout was skipped. **Neither candidate is promoted.** The 12-seed margin intervals cross zero, and no official Kaggle ladder test was run. Raw games, summaries, and the empty holdout selection are in `eval_run/` and `sub67_paired_eval_results.zip`.
