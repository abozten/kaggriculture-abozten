# Submission 45 (experimental; not promoted)

The final 80-pair holdout gained 29.34 coins in mean margin, with win score
71.25% -> 72.50%. The seed-bootstrap interval was [-61.28, +152.91], so this
is not a reliably established upgrade. Submission 44 remains the incumbent.

Standalone fork of Submission 44. The candidate lowers the minimum marginal
price for **optional** early milk sales from 140 to 100 coins. The existing
opening-specific floor still applies (128 for the 133-coin opening fingerprint).
The existing parent market orders, farmer/hand commands, route selection,
wheat pump, other product sales, and opening-conditioned thresholds are preserved.

This hurdle limits our own order volume; simultaneous rival sales can still
reduce realized prices. It is not an execution-price guarantee.

## Build and test

Run from this directory:

```powershell
python tools/build_submission.py
python -m pytest -q
python tools/check_parity.py
```

Outputs are `dist/main.py` and `dist/submission.tar.gz`. The archive contains
only root-level `main.py`. No submission to Kaggle is performed by these commands.
The frozen legacy runtime, Sub40C layer, and payloads are identical to Sub44.

## Evaluation

`tools/official_check.py` loads each agent afresh for every game, logs artifact
and opponent hashes, and compares identical seed/opponent/seat cells. Default
mode runs the complete installed Kaggle framework. `--direct` calls the same
installed Python game interpreter and bypasses framework schema checks and
agent timeout enforcement. It is not the C++ simulator. The direct runner was
cross-checked against all 12 full-framework development results.

Example from the repository root (use a fresh output file for a different artifact):

```powershell
python submissions/submission_45/tools/official_check.py --direct --start 745400 --seeds 8 --opponents v54 v50 sub39 pipe16 sub44 --out submissions/submission_45/reproduction.jsonl
python submissions/submission_45/tools/summarize.py submissions/submission_45/reproduction.jsonl
```

The selected policy and its holdout decision are documented in `REVIEW.md`.
Research artifacts and JSONL logs retain rejected experiments. Recreate the
isolated screening variants with `python tools/make_variants.py`; do not upload
the files in `research`.
