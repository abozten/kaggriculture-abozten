# Agent working rules (Sub42)

## Context policy

Do **not** read `dist/main.py` unless debugging the bundler. It is a generated Kaggle artifact.
Do **not** open files under `src/kaggriculture/payloads/`; they are encoded data, not source.

For current strategy work, start with:

1. `REPO_MAP.md`
2. `src/kaggriculture/layers/sub42.py`
3. the relevant tests
4. only then inspect `src/kaggriculture/legacy/sub39_runtime.py` for a specific referenced symbol

Use `analysis/top_level_symbols.json` or ripgrep to locate legacy symbols instead of loading the whole legacy runtime.

## Behavior preservation

The legacy Submission-39 wrapper chain AND the Sub40C layer are frozen. Do not
reorder their `agent` wrappers. `tools/build_submission.py` creates the
single-file Kaggle artifact (legacy + sub40c body + sub42 body).
Run `python tools/build_submission.py` and `pytest` after structural edits.

## Lessons (probe-proven, do not retry without new evidence)

- Premium sale floors above 30% of base strand stock into the terminal dump.
- Worker grafting (PICKUP/PLACE/FEED on route-owned units) causes escapes.
  Route surgery happens at route SELECTION (`router_state`), never at workers.
