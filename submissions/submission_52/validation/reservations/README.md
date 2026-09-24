# Farm reservation repair

The retained change retries overdue plan events, assigns available tiles incrementally, and counts completed assignments so an event cannot be booked twice. Older commitments get first access to newly available space. Crop jobs use their own reservation date instead of the first event naming that crop. Reservation bookkeeping is private to the controller and no longer mutates the input plan.

Animal housing preparation keeps its original timing. Animal purchases still count only reservations due today. This matters for the small default plan's opening.

## Final result

**Retained as an executor correctness fix; not promoted as a competition policy.** All 11 regression tests pass. The default plan's actions are unchanged on the checked games. The larger plan now completes its strawberry commitments, but its competitive gain is not established and it still has animal escapes.

| Check | Coverage | Result |
|---|---|---|
| Development screen | Seed 5200001, herd_safe, both seats, both plans, fixed router work | Default margin unchanged; larger-plan paired margin +3,505 in each seat |
| Default action parity | Seeds 5200101-5200103, herd_safe and v57, both seats, fixed router work | 12/12 complete action hashes match the original; zero wall-clock cutoffs |
| Larger-plan holdout | Fresh seeds 5200201-5200203, herd_safe and v57, both seats, production router deadlines | 12 paired comparisons / 24 games; mean live margin delta +4,026.92 |

The larger-plan holdout has mean paired gains of +6,800.50 versus herd_safe and +1,253.33 versus v57. Nine paired margins improve and three regress. A seed-clustered bootstrap 95% interval is [-7,718.75, +12,602.75], so the gain remains uncertain. Both policies lose all 12 games: zero favorable or adverse win flips. The router's production deadlines remain timing-sensitive, and three holdout seeds give limited coverage.

The candidate plants all 33 scheduled strawberries in every larger-plan holdout game; the original plants 26-29. Candidate own money rises from the baseline mean 34,133.25 to 60,630.25, but opponents also benefit, which is why the paired-margin result above is the relevant competitive measure. Candidate animal escapes total 2 across the 12 games, versus 1 for the baseline; the full executor's no-escape gate is still unmet.

Every final comparison finishes all 720 states with both players `DONE` and zero caught controller errors. The maximum measured candidate action duration in the production-deadline holdout is 0.6255 seconds. Tests cover late land, partial commitments, retries against newly mature filler, duplicate prevention, ordering, crop dates, early animal preparation and purchase dates.

Final `farm.py` SHA-256: `32296ca28590dea4d8d6f3b08856e6c52f1805f59e5933bfc4fdcc378c56ddf4`.

## Evidence and reproduction

`baseline/` contains the original `farm.py` and unchanged `routing.py`. The final candidate is `../../src/farm.py`; results for it have the `narrow_` prefix. JSONL records include source hashes, seed, opponent, seat, final live margin, successful plantings, action hashes, controller errors and final engine status. Each run also writes a manifest with engine and opponent hashes. No competition submission was made.

Run from the repository root:

```powershell
python -m pytest submissions/submission_52/tests -q

# Final larger-plan holdout: repeat for v57.
python submissions/submission_52/tools/compare_farm.py submissions/submission_52/validation/reservations/recheck_sub50_herd_safe.jsonl --baseline submissions/submission_52/validation/reservations/baseline --plans sub50 --opponents herd_safe --seeds 5200201,5200202,5200203

# Default-plan action parity: repeat for v57.
python submissions/submission_52/tools/compare_farm.py submissions/submission_52/validation/reservations/recheck_fidelity_herd_safe.jsonl --baseline submissions/submission_52/validation/reservations/baseline --plans fidelity --opponents herd_safe --seeds 5200101,5200102,5200103 --deterministic
```

The harness runs both seats and both policies for each cell. Its default is serial execution, which works under the Windows sandbox. Runs are resumable; changed sources require a new output file. Deterministic baseline records can be reused with `--reuse-baseline` only when the baseline, engine, opponents and evaluation mode match.

`--deterministic` retains the router's existing 60,000-evaluation budget and enlarges its safety deadline in both policies. This is a research setting for action parity and repeatable screens. The production router regularly hits its wall-clock deadline, so ordinary runs may vary even for the same seed. The final larger-plan holdout uses the production deadlines. Scores are candidate-minus-baseline final **live opponent margin**, not own cash.

## Rejected broader change

`full_dates/` preserves an earlier version that also deferred animal housing until its reservation date. Its ordinary-timing results looked favorable overall, but fixed-work comparisons exposed a large default-plan regression on seed 5200102. That housing change was removed. Files named `screen_fixed`, `holdout_*`, and `fixed_holdout_*` belong to this rejected broader version and must not be attributed to the retained code. Its incomplete fixed-work sweep was stopped once the regression was established.
