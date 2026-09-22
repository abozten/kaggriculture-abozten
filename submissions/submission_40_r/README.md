# submission_40_r

This is the modular development repository for the Submission 40 Kaggriculture
agent. The active strategy is split into small modules under
`src/kaggriculture/layers/`. The historical Submission 39 runtime is retained
as a compatibility module in `src/kaggriculture/legacy/`; its wrapper order and
shared global namespace are significant to the agent's behavior. Route data
lives in `src/kaggriculture/payloads/`.

## Layout

| Module | Responsibility |
| --- | --- |
| `bootstrap.py` | Legacy bridge, constants, counters |
| `economics.py` | Exact market prices, revenue, town drain |
| `reserves.py`, `liquidity.py` | Cash and shed reserves, required liquidity |
| `state.py` | Persistent state and rival flow estimates |
| `sales.py` | Sale timing and marginal quantity search |
| `pump.py` | Wheat round trip simulation and volume selection |
| `orders.py` | Market intent selection and funding order |
| `controller.py` | Worker repairs, deposits, pump, market integration |
| `entrypoint.py` | Final agent and telemetry |

Import the development agent with `PYTHONPATH=src` and
`from kaggriculture import agent`. The package requires no installed runtime
dependencies. Local games require `kaggle-environments`.

## Pack for Kaggle

From this directory:

```bash
python tools/pack_kaggle.py
```

The packer writes `dist/main.py` and `dist/submission.tar.gz`. The archive
contains `main.py` at its root and is ready for a Kaggle competition upload.
It embeds both payloads, so the submitted agent requires no package files.

```bash
kaggle competitions submit kaggriculture -f dist/submission.tar.gz -m "submission_40_r"
```

Run `python -m pytest` before uploading. The packer checks source markers and
Python syntax. The test suite also checks the packaged archive and the known
Submission 40 source hash. This fork initially preserves that exact source:
`e2e1d7d0f75d08d1116b7d7d2dbe22b6e48377056770b3c9d808141b9d77316e`.

Each strategy module has development imports above `# KAGGLE_BODY_START`.
The packer reads the source below that marker in `MODULES` order and appends
it to the legacy runtime in a single namespace. When editing a module, keep
the development imports current and leave the marker in place.

The fork is self-contained after the one-time split from `submission_40`.

## Whole-season economics experiment

The frozen comparison agent is `../submission_40/dist/main.py` (SHA-256 in
`search_manifest.json`). `layers/season_policy.py` contains a separate
whole-season candidate with five phase plans. Its selection switch in
`layers/entrypoint.py` stays off until a paired holdout has a positive
seed-clustered 95% lower bound on win-score improvement.

The local search uses `rl/engine/core/sim.hpp` through a small C++ bridge. It
executes the candidate and live opponent Python policies from C++ observations;
the simulator controls every state transition. Build it on Windows with:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/build_cpp_bridge.ps1
python tools/pack_kaggle.py
python -m pytest -q
python tools/economics_search.py --stage search --seeds 2
python tools/economics_search.py --stage validation --seeds 100
python tools/economics_search.py --stage holdout --seeds 125
```

Search results are resumable JSONL. The runner stops early when every seeded
farm schedule loses its live baseline games by more than 50,000 coins. Use
`python tools/benchmark_economics.py --seeds 10` for the narrower economic
accounting comparison. `python tools/summarize_results.py` writes the paired
results and artifact hash to `ECONOMICS_REPORT.md`. The C++ port remains local
research code and is not part of the Kaggle archive.
