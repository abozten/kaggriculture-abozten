# Submission 65

Submission 65 packages the isolated V115 candidate from Submission 64. It retains the frozen Sub62 policy as its base and adds the narrowly gated Ghost Rule recovery branch for the `BRUNCH_SPOT|SMOOTHIE_SHOP` opening-shop pair.

## Evidence and status

The recorded fixed-replay feedback is 73/76 positive margins overall (38/40 and 35/36 across the two Sub62 upload batches) and 9/9 positive clone/similar loss rows. The Ghost Rule replay margin is +$93. The other 75 results in the two-upload table are reused from the earlier exact replay table because this branch is unique to the Ghost opening-shop pair; the 76 games were not rerun from scratch.

**Status: experimental, not promoted.** These results are pinned-replay feedback, not fresh paired-seed validation or official live-submission evidence. Submission 62 remains unchanged and is still the incumbent.

## Local direct head-to-head screen

Sub65 was run against each local build for four fixed seeds (`424243`, `528972`, `633701`, `738430`), once in each seat per seed: 8 completed games per opponent, 64 games total, with no runtime errors. Win percentage counts wins as 1 and draws as 0.5.

| Opponent | W-D-L | Win rate | Mean margin |
|---|---:|---:|---:|
| Sub58 | 4-0-4 | 50.0% | +$322 |
| Sub62 | 3-0-5 | 37.5% | -$270 |
| Sub63 | 3-0-5 | 37.5% | -$270 |
| cha22 | 6-0-2 | 75.0% | +$558 |
| herd_safe | 8-0-0 | 100.0% | +$1,018 |
| pop_robust | 8-0-0 | 100.0% | +$1,939 |
| v57 | 8-0-0 | 100.0% | +$2,165 |
| pipe16 | 8-0-0 | 100.0% | +$1,973 |
| **All eight** | **48-0-16** | **75.0%** | — |

This is a small local fast-simulator screen, not a broad estimate of live Kaggle strength. None of these four seeds had the candidate's `BRUNCH_SPOT|SMOOTHIE_SHOP` trigger, so its special recovery branch did not activate; the Sub62 matchup therefore screens the inherited policy, not that branch. The paired score table above remains a different measure: 73/76 positive margins (96.1%) against recorded human opponents, with 75 of those rows reused from the earlier exact-replay feedback.

Reproduce with `python submissions/submission_65/tools/paired_head_to_head.py submissions/submission_65/runs/h2h_paired_4seed.jsonl 4 1`; results are in `runs/h2h_paired_4seed.jsonl`.

## Files

- `main.py`: root entry point for packaging and local runner compatibility.
- `dist/main.py`: identical standalone entry point for Kaggle packaging.
- `build/clone_composite_v115_ghost_k8_positive.py`: preserved candidate source.
- `runs/`: copied exact-replay and feedback records used to describe this candidate.
- `runs/h2h_paired_4seed.jsonl`: local direct head-to-head games summarized above.
- `tools/paired_head_to_head.py`: serial, resumable evaluator for the direct screen.

Submit with `kaggle competitions submit kaggriculture -f dist/main.py -m "Submission 65"`.
