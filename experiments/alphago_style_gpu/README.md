# GPU self-play pilot (2026-09-26)

Status: **experimental; no promotion**.

This is an AlphaGo-inspired policy/value self-play pilot using the existing
`rl/engine/train_ppo.py` trainer and C++ macro-decision simulator. It uses PPO
and frozen league snapshots. It does **not** implement Monte Carlo tree search.
The base policy is the engine's option-0 submission-25 agent, not the current
competition submission.

Training used the RTX 5070 via PyTorch CUDA (`2.11.0+cu128`):

```powershell
python -u rl/engine/train_ppo.py --run alphago_style_20260926 --games 256 --threads 8 --iters 24 --T 256 --epochs 2 --minibatches 8 --snapshot-every 8 --save-every 8 --seed 260926
```

It completed 24 iterations and 7,423 simulator episodes. The checkpoint and
flushed logs are in `rl/engine/runs/alphago_style_20260926/`.

The paired screen starts two simulator pools with identical RNG seeds and
frozen option-0 opponents. It compares only each game's first episode, before
the pools can diverge on auto-reset:

```powershell
python experiments/alphago_style_gpu/evaluate.py --checkpoint rl/engine/runs/alphago_style_20260926/ckpt.pt --games 256 --seed 76260926 --output experiments/alphago_style_gpu/greedy_eval.json
python experiments/alphago_style_gpu/evaluate.py --checkpoint rl/engine/runs/alphago_style_20260926/ckpt.pt --games 256 --seed 76260926 --sample --output experiments/alphago_style_gpu/sample_eval.json
```

| Policy | Mean paired margin change | Improved / worsened / tied | Nondefault decisions |
|---|---:|---:|---:|
| Greedy network | 0 | 0 / 0 / 256 | 0 / 54,116 |
| Sampled network | -54.79 | 52 / 114 / 90 | 1,473 / 54,116 |

The greedy network learned no effective policy change; sampled exploration was
worse on this screen (paired bootstrap 95% interval for its mean margin change:
-80.00 to -30.05 coins, 10,000 resamples with seed 26). These results are C++ bridge diagnostics, not official
Kaggle evidence. The C++ engine is an older submission-25 port, and this
screen does not establish performance against the current submission or live
opponents. Keep the incumbent untouched.
