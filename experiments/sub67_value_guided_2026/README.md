# Sub 67 value-guided market BC on Colab A100

Status: **experimental, not promoted**. This is an independent GPU experiment while the local Sub 67 market-gate PPO runs. It does not change `build/v2f/main.py` or the PPO run.

The 2026 [VGM2P paper](https://arxiv.org/abs/2604.08174) uses global advantage values to guide conditional behavior cloning. This experiment tests that idea with a much smaller method: a frozen v2 trunk, four-fold out-of-episode value estimates, clipped advantage weights, and market-head-only fine-tuning. It does **not** implement MeanFlow, a joint multi-agent policy, or VGM2P's claimed results.

## Start

1. Run `python experiments/sub67_value_guided_2026/make_bundle.py` locally. This only reads the existing replay tensors and writes a roughly 170 MB ZIP; it performs no training or simulation.
2. Open `sub67_value_guided_colab.ipynb` in Colab with an A100 runtime. Upload `sub67_value_guided_bundle.zip` when prompted, or set `BUNDLE` to its Drive path.
3. Run all cells. The notebook runs a strength-zero control and a value-weighted candidate from the same frozen v2 checkpoint, then downloads candidate builds, metrics, and logs.

The training split is episode ID modulo 20: 2–19 fit the critic and policy, 1 calibrates market thresholds, and 0 reports offline held-out market loss. Twenty-eight records with seed zero are excluded because that seed repeats; the remaining worlds have unique seeds. The value targets are terminal margin normalized within DSM submission style and seat. The critic predicts each training game's score from out-of-fold states. Weight clipping and market-head-only tuning limit drift. These choices reduce obvious leakage and confounding but cannot establish causal action values from one trajectory per world.

The notebook's artifacts are **screening output**, including its offline held-out loss. Before considering promotion, compare the packaged candidates and the strength-zero control with frozen v2f in paired live games against relevant opponents and older submissions, identical seeds, both seats, and disjoint holdouts. Report win outcomes, opponent margins, and runtime failures. Do not rank candidates solely by imitation loss.

The supplied `data2` contains 1,644 replayed DSM seat-games (about 152 MB compressed). The model and code add roughly 20 MB to the upload bundle. Colab must have enough system RAM for the uncompressed arrays and a CUDA runtime; an A100 is appropriate.

## Paired full-game Colab screen

After downloading `sub67_value_guided_results.zip` into this directory, run `python experiments/sub67_value_guided_2026/make_eval_bundle.py`. Open `sub67_paired_eval_colab.ipynb` on an A100 or RTX PRO 6000 Blackwell runtime and upload the generated `sub67_paired_eval_bundle.zip` (about 32 MB). The notebook installs the pinned Kaggle environment, runs a frozen-v2f smoke game, then a resumable 12-seed development screen across six callable opponents and both seats. Candidates with positive paired margin and nonnegative win-score change enter a disjoint 24-seed holdout. It downloads `sub67_paired_eval_results.zip` with every game row, progress log, and summary.

The game rules come from the official Kaggriculture interpreter. The gauntlet batches clone neural-network inference on the GPU; numerical near-ties can sometimes differ from the standalone NumPy submission. Thus the screen is closed-loop evidence but still requires exact packaged-agent and official Kaggle checks before promotion. Development and holdout seeds are verified absent from the archived BC dataset. The incumbent remains frozen.

## Six-core CPU evaluation

The same bundle also runs without a GPU. Copy `sub67_paired_eval_bundle.zip` to the server and extract it into a fresh directory. From that directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install numpy jsonschema requests
.venv/bin/python -m pip install --no-deps kaggle-environments==1.32.7
.venv/bin/python experiments/sub67_value_guided_2026/paired_eval.py smoke --backend cpu
.venv/bin/python experiments/sub67_value_guided_2026/paired_eval.py dev --backend cpu --procs 6 --threads 1
.venv/bin/python experiments/sub67_value_guided_2026/paired_eval.py holdout --backend cpu --procs 6 --threads 1
```

The CPU path executes the packaged NumPy agents through the official Kaggriculture interpreter. The smoke game must match `[108215.0, 108185.0]` before the screen. Results are appended to `experiments/sub67_value_guided_2026/eval_run/*.jsonl`, so rerunning a stage skips completed games. The holdout stage runs only candidates that pass the development screen; an empty selection is a valid outcome. The lightweight dependency install omits unrelated Kaggle environment extras and was verified with the smoke game on Ubuntu 24.04/Python 3.12.
