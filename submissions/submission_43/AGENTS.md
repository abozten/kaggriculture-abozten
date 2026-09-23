# Working on Submission 43

- Keep `legacy/sub39_runtime.py`, `layers/sub40c.py`, and both encoded payloads frozen.
- Edit the final layer in `src/kaggriculture/layers/sub43.py`.
- Build with `python tools/build_submission.py` and run `python -m pytest -q`.
- Promote only after paired holdout games against Sub39, Sub40, and live external opponents clear the median-margin target without runtime failures.
