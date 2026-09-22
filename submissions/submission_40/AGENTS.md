# Agent working rules

## Context policy

Do **not** read `dist/main.py` unless debugging the bundler. It is a generated Kaggle artifact.
Do **not** open files under `src/kaggriculture/payloads/`; they are encoded data, not source.

For current strategy work, start with:

1. `REPO_MAP.md`
2. `src/kaggriculture/layers/sub40c.py`
3. the relevant tests
4. only then inspect `src/kaggriculture/legacy/sub39_runtime.py` for a specific referenced symbol

Use `analysis/top_level_symbols.json` or ripgrep to locate legacy symbols instead of loading the whole legacy runtime.

## Behavior preservation

The legacy Submission-39 wrapper chain is frozen. Do not reorder its `agent` wrappers.
`tools/build_submission.py` creates the single-file Kaggle artifact.
Run `python tools/build_submission.py` and `pytest` after structural edits.

## Refactoring order

Extract current Sub40C logic before touching historical layers:

- economics / exact pricing
- MPC state and rival flow
- liquidity constraints
- quantity optimizer
- order compiler
- controller

Prefer explicit parameters and small dataclasses over additional module globals.
