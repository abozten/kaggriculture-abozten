# Economics experiment result

The modular agent uses corrected post-buy prices, executable market fills,
physical-stock sale clamps, and the standard 30% premium sale floor. The frozen
Submission 40 bundle is the paired benchmark. The new whole-season scheduler
remains disabled because it did not qualify for validation.

## Paired live results

- Accounting changes with the old high sale floors: 100 paired games; win score 0.310 vs 0.280; mean margin delta -0.4; favorable/adverse flips 10/5; seed-bootstrap 95% lower bound -0.030; candidate runtime failures 0.
- Lower premium floors against the same corrected agent: 100 paired games; win score 0.530 vs 0.310; mean margin delta +1,509.9; favorable/adverse flips 25/0; seed-bootstrap 95% lower bound +0.140; candidate runtime failures 0.
- Lower premium floors against frozen Submission 40: 100 paired games; win score 0.530 vs 0.280; mean margin delta +1,509.5; favorable/adverse flips 35/1; seed-bootstrap 95% lower bound +0.150; candidate runtime failures 0.
- Fresh holdout of the final package: 100 paired games; win score 0.720 vs 0.320; mean margin delta +1,237.2; favorable/adverse flips 49/0; seed-bootstrap 95% lower bound +0.270; candidate runtime failures 0.

The live panel contains frozen Submission 40, Submission 39, v54, pipe16, and
ahmetberat, in both seats. Each reported score is from paired seeds and opponent
cells. The bootstrap samples seed clusters; it does not treat individual games
on one seed as independent.

## New farm scheduler screen

20 full games on the final build against the frozen live baseline;
best margin -111,746 coins. The first-round stop rule fired, so the
planned 4,000-game validation and 2,500-game holdout were not spent on an
unqualified scheduler. One passive-game diagnosis: baseline: bank 155,341, sales 325,757, harvest actions 493; season_candidate: bank 20,788, sales 26,954, harvest actions 179.
The search used the exact C++ engine with the Python planner providing actions;
a second native C++ copy of the losing planner was not built after this screen.

## Delivery

Build SHA-256: `0fa9a2bb58f6d78b99710dacc884795a7fe2dbde9d19d6a52816e883e1251b40`. Kaggle archive:
`dist/submission.tar.gz`. It contains root `main.py`; `agent` is the corrected
legacy strategy, and `candidate_agent` is the disabled whole-season experiment.
The C++ engine is local evaluation code and is not shipped. No competition
submission was made.
