# Returned MMPQ clone experiment

The selected `mmL_market` model is closer to MMPQ's recorded cash outcomes, but it has no demonstrated
competitive improvement over original mmL. It is rejected for promotion. The incumbent is unchanged.
The `long` and `turn` arms have internal imitation results only; their full-game performance is unverified.

All stages completed in 11.3 minutes: 363/363 pinned jobs, 264/264 unique live jobs, and 4/4 official-framework
NumPy execution checks. There were zero reported runtime errors. All three package hashes match selection;
input-manifest and baseline hashes match the frozen local bundle. The split is 131 training / 27 calibration /
27 validation episodes, with no parent-corpus or external teacher-world leakage in calibration/validation.
The 121 external MMPQ worlds were already examined before this experiment and are not a new unseen cohort.

| Screen | Original mmL | Selected mmL_market |
| --- | ---: | ---: |
| MMPQ teacher-world wins | 81/121 (66.9%) | 85/121 (70.2%) |
| Live versus R4 | 33/48 (68.8%) | 29/48 (60.4%) |
| Live versus dsmT_R4a | 37/48 (77.1%) | 36/48 (75.0%) |
| Teacher own-cash mean absolute error | $5,587 | $4,727 |
| Teacher margin mean absolute error | $7,777 | $6,481 |

The pinned margin delta versus original mmL is -$592/game, bootstrap 95% CI [-$2,478, +$1,157].
Thirteen wins flip favorably and nine adversely. Against R4, the selected clone remains -$12,754/game
on these teacher worlds; R4 wins 92/121 (76.0%). Pinned rivals replay recorded actions, so these are diagnostics.

The live paired margin delta versus original mmL is -$1,247/game against R4 and -$999/game against dsmT_R4a.
Pooling both opponents and both seats within each of 24 fresh seeds gives -$1,123/game,
seed-cluster bootstrap 95% CI [-$2,920, +$582]. This sample does not establish a statistically clear regression,
and it provides no evidence for an improvement. The original and new fine-tunes use different data splits,
so the comparison does not isolate the effect of market-loss weighting.

Internally selected checkpoints are at zero-based epoch 9 (the tenth epoch); training stops after 14 epochs
under the patience rule. The three arms have nearly identical selection scores: long 0.2972,
market 0.2932, turn 0.2959. These scores compare with the generic parent, not with original mmL on
the same untouched imitation-validation split.

For the selected model, individual unit-label accuracy is 93.0%, whole-unit-turn accuracy 51.4%,
market nonzero bucket accuracy 65.3%, and joint encoded-turn accuracy 37.2%.
Joint encoded-turn accuracy falls from 85.3% on days 0-5 to 29.2% on days 6-19 and 19.5% on days 20-29.
Late unit accuracy is 91.8%; late market-turn accuracy is 49.4%. These are unmasked unit argmax and calibrated
market-bucket metrics, not exact runtime action lists. They identify an unresolved late-game imitation gap.

Torch/NumPy CPU parity passes on 32 held-out turns per arm. The full-game screening uses the batched GPU
harness, which can make different near-tie decisions from NumPy. The official NumPy check covers one
independent seed and both seats: two candidate games plus two R4 reference games, all 719 turns, no errors,
and maximum candidate callback time 28.7 ms. This checks execution, not the full GPU screen's reproducibility.

The inherited market representation also loses order and quantity information on teacher actions.
Longer training in this same recipe reached a validation plateau; this run does not resolve those representation
limits or establish faithful full-game cloning. Future changes need a new teacher cohort for final selection
and packaged NumPy, paired both-seat validation across a wider opponent field before promotion.

Numbers are independently recomputed from raw JSONL in `independent_audit.json` by `../audit_results.py`.
The returned `report.json` is preserved as received.
