# Farm reservation repair

The retained change retries overdue plan events, assigns available tiles incrementally, and counts completed assignments so an event cannot be booked twice. Older commitments get first access to newly available space. Crop jobs use their own reservation date instead of the first event naming that crop. Reservation bookkeeping is private to the controller and no longer mutates the input plan.

Animal housing preparation keeps its original timing. Animal purchases still count only reservations due today. This matters for the small default plan's opening.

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
