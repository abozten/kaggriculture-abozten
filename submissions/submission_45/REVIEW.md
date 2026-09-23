# Submission 44 review and Submission 45 experiments

## Baseline

Submission 44 is preserved. Frozen bundle SHA-256:
`30decdcafe15e1fcdbe235ace19f9a937ee61864c5c352f64a7dd8e3e981a41f`.
All games use the installed `kaggle-environments==1.32.7` Python interpreter,
720 configured episode steps / 719 agent turns. Each game imports fresh agent
modules. Scores below are candidate margin minus baseline margin with matching
seed, seat, and live opponent; they are not changes in own cash alone.

## Findings and isolated experiments

1. **Batch sale thresholds only protect the first unit except for milk.**
   The extra-sale layer submits the full shed quantity of other products whenever
   their opening quote meets the hurdle. Generalizing milk's sequential cap looked
   better on seed 745100 (+154.17 across six both-seat pairs) but failed disjoint
   seeds 745200-745204: **-118.13** over 30 pairs, with one adverse win flip.
   Opponent means were v54 -276.8, Sub39 -77.6, v50 0. Rejected.
2. **Exact opening-spend fingerprints are fragile.** Setting every early-sale
   floor to 30% lost 671 margin against v50 on the development seed and gained
   nothing against v54/Sub39. Kept the existing thresholds.
3. **Selling every turn is not automatically better.** Removing the modulo-four
   gate gave +102 vs v54, -35 vs v50, and -243 vs Sub39 on seed 745100, seat 0.
   Rejected.
4. **The extra-sale layer reads pre-action shed stock.** Using the existing
   projected-shed helper made no difference in the three development cells.
   The parent already uses that helper. No competitive improvement established;
   not included in the selected policy.
5. **Selective egg/strawberry caps had no effect** in the same three cells.
6. **Milk's optional minimum needs paired validation.** Lowering 140 to 120
   gave +12 / -93 / +12 against v54 / v50 / Sub39. Raising it to the base price
   of 160 gave **+380 / 0 / +682**. A separate six-cell confirmation on seeds
   745200-745201, seat 0, gave +2.17 on average with no negative deltas.
   These are development results, not holdout evidence.

The milk rule protects only the modeled prices along our own order. Opponents'
concurrent sales can lower actual fill prices, so the hurdle and inherited
`milk_early_rev` telemetry must not be described as guaranteed realized revenue.
All variants preserve parent-required sales, worker actions, routes, and pumping.

## Reproducibility and verification

- `research/*.py` and corresponding JSONL files preserve the isolated trials.
- `tools/make_variants.py` recreates the eight narrow screening variants.
- `rejected_all_caps.jsonl` contains the complete broad-cap holdout.
- `screen.jsonl` and `direct_screen.jsonl` match final banks and statuses in all
  12 framework/direct runs of the original broad-cap screening artifact.
- `final_framework_check.jsonl` checks the 100-coin policy through the full
  framework against v54 and Sub39 on seed 745306, seat 0. It matches the direct
  development results exactly.
- `parity.json` compares development and bundle actions through a whole live
  game and verifies the frozen files. Zero mismatches and controller errors.
- `python -m pytest -q` checks milk marginal limits, parent-sale preservation,
  sale windows, order slots, source structure, bundle hash, and archive contents.

## Rejected 160-coin holdout

Seeds 745300-745307, both seats, five opponents, 80 paired cells / 160 games:
**-83.4125** mean margin delta. v54/Pipe16 -96.5 each; Sub39 -91.9375;
Sub44 -130.25; v50 -1.875. Win score (ties worth one half) remained 0.80.
Four Sub44 ties became wins and four became losses. No runtime/controller errors.
Rejected despite the strong development-seed gains. Raw results are in
`rejected_milk160.jsonl` and `milk160_holdout_*.jsonl`. The exact packaged
artifact is retained as `research/milk160_packaged.py`.

## Final lower-floor candidate

After rejecting 160, seed 745306 was explicitly reused for development, so it
is **not holdout evidence** for the next candidate. Isolated 120/100 minimums
produced these paired deltas in seat 0:

| Minimum | v54 | v50 | Sub39 | Sub44 |
| --- | ---: | ---: | ---: | ---: |
| 120 | +324 | -244 | +471 | +289 |
| 100 | +397 | -244 | +593 | +362 |

Both minimums gave +12 / -93 / +12 on the original three-opponent seed 745100.
Selected 100 for the final independent holdout. It still respects the existing
80%-of-base floor for a 133-coin opening, giving an effective minimum of 128
in that case. This is a quantity change to optional milk sales; required parent
orders and all other policy decisions are preserved.

## Final holdout

Preselected fresh seeds: 745400-745407. Opponents: v54, v50, Sub39, Pipe16, Sub44.
Both seats: 80 paired cells / 160 games. This uses the direct official-interpreter
runner, which bypasses framework schema validation and timeouts. Full-framework
checks and observed call timing are recorded separately; this is not a Kaggle
ladder evaluation or a C++ bridge evaluation.

**Decision: retain the 100-coin version as an experimental Submission 45;
do not promote it over Submission 44.** The panel mean is positive, but the
seed-clustered uncertainty interval includes meaningful regression.

| Opponent | Paired games | Mean margin change |
| --- | ---: | ---: |
| v54 | 16 | +27.56 |
| v50 | 16 | -20.38 |
| Sub39 | 16 | +137.69 |
| Pipe16 | 16 | +27.56 |
| Sub44 | 16 | -25.75 |
| **All** | **80** | **+29.34** |

- Median paired change: 0; worst -828, best +1014.
- Win score (ties count as half a win): **71.25% -> 72.50%**.
- Four ties became wins, two ties became losses; the remaining outcomes stayed
  in the same win/tie/loss category. The win-score gain came against Sub44.
- Eight seed means: -16.2, 0, -109.2, +146.8, 0, +390.4, -94.7, -82.4.
- Exploratory seed-clustered bootstrap 95% interval: **[-61.28, +152.91]**
  coins, 10,000 resamples with RNG seed 45. Eight seeds are a small sample.
- All 160 games reached DONE; zero masked controller errors.
- Final verification: **19 tests passed**, 719/719 development/packed actions
  matched; the frozen runtime, Sub40C source, and payloads are byte-identical
  to Submission 44. Maximum observed packed-agent call in the parity run was
  0.156 seconds (local timing, not a Kaggle latency guarantee).

Final packed-agent SHA-256:
`bbb14a1574e30994b2ac644206c133ac00813b8e8a1c7f5270f9b2eeb6d4b5f6`.

`dist/main.py` and `dist/submission.tar.gz` contain this experimental 100-coin
candidate. The archive contains only root `main.py`. Submission 44 is unchanged;
no candidate was uploaded to Kaggle. Use the incumbent when a reliably validated
upgrade is required. Raw final results are in `final_holdout.jsonl` and its
per-opponent shards; `final_summary.json` is reproduced by `tools/summarize.py`.

