# Sub67 frozen-checkpoint ensemble pilot

Status: **experimental, not promoted**. This isolates a test-time ensemble of the frozen v2f and v3f clones while the separate local PPO run continues. It changes no incumbent or PPO file.

See [RESULTS.md](RESULTS.md) for the completed development, holdout, and unmodified-interpreter checks and the decision.

The supplied competition research suggested checkpoint ensembling as a cheap test-time method. This pilot tests that suggestion; it does not implement PAR, OPR, MAPLE, or another 2026 RL algorithm.

`build.py` reads the two frozen single-file builds and writes:

- `build/ens_market50/main.py`: v2f unit logits, equal-probability blend of v2f/v3f market predictions.
- `build/ens_full50/main.py`: equal-probability blend of unit and market predictions.

Both use the mean of the two calibrated market thresholds and keep v2f's legal masks, inventory clamps, market order construction, and final-turn liquidation. They are about 16.1 MB each. The build script checks that both frozen agents use the same feature encoder and network code, then writes hashes to `build_manifest.json`.

`paired_eval.py` runs full 720-turn games on the official Kaggriculture interpreter with the packaged NumPy networks. For this local screen, weed draws use a separate per-game RNG so a changed farm action cannot change the later shop schedule under the same seed. The controlled smoke game confirmed equal shop schedules across the baseline and both candidates. This changes the local random stream, so any promising candidate also needs evaluation with the unmodified interpreter.

Development: 12 fresh seeds, both seats, six opponents (v2f, v3f, Sub66, Sub58, `pop_robust`, `cha22`), 420 distinct games. A candidate advances to 24 disjoint holdout seeds only if its candidate-minus-v2f mean paired margin is positive and its win-score change is nonnegative. A tie counts as half a win. Results and progress logs are under `eval_run/`.

`plain_eval.py` is a separate check on 12 further disjoint seeds against v2f and v3f, using the unmodified interpreter RNG. It runs only candidates that pass the controlled-RNG holdout and writes `plain_run/`. Even a positive result there remains local evidence; promotion also requires the official Kaggle ladder and package checks.

From a checkout with `numpy`, `jsonschema`, `requests`, and `kaggle-environments==1.32.7` installed:

```bash
python experiments/sub67_ensemble_2026/build.py
python experiments/sub67_ensemble_2026/paired_eval.py smoke --backend cpu
python experiments/sub67_ensemble_2026/paired_eval.py dev --backend cpu --procs 6 --threads 1
python experiments/sub67_ensemble_2026/paired_eval.py holdout --backend cpu --procs 6 --threads 1
python experiments/sub67_ensemble_2026/plain_eval.py --procs 6
```

The game JSONL files are resumable and keep completed games when a stage is rerun. The generated candidate builds are under `submissions/submission_67/build/ens_*`.
