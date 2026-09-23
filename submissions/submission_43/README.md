# Submission 43 candidate

This is a separate candidate fork of Submission 42. The older route and Sub40C
market layers remain frozen. `src/kaggriculture/layers/sub43.py` adds one market
rule: on the first turn after each four-turn town drain, sell produce already in
the shed if its current unit price is at least half its base price. Existing
sale orders keep their place; new sales use spare market order slots.

The rule passed a five-seed paired screen using the local C++ bridge. The
screen is research evidence only; it does not establish the 500-coin target on
unseen seeds or the official Kaggle engine. The frozen baseline is
`../submission_42/dist/main.py`.

Build the self-contained Kaggle agent with `python tools/build_submission.py`.
The output is `dist/main.py`. Run `python -m pytest -q` for package checks.
