# Sub 67 C++ counterfactual and GPU RL pilot (2026-09-28)

**Status: rejected, experimental, not promoted.** The frozen public Sub 67 build
is `build/v2f/main.py` (SHA-256
`379f2b01a955086b3f585e09ffea1e71177c6f8d4ff6616e7a64989635584503`).
The separate `build/order_bandit/main.py` is a failed candidate. No live policy
file, upload, or incumbent model was changed by this experiment.

## Reproduce

The ten official loss replays for ref `56619169` are saved here as
`episode-*-replay.json.gz`. On Windows with Python, PyTorch/CUDA, Kaggle
Environments 1.32.7, and MSYS2 UCRT64 GCC:

```powershell
python -u submissions/submission_67/tools/run_loss_pipeline.py
```

That runner converts the replays, builds the C++ tools, requires ten exact
replay parity passes, generates counterfactual data, trains both small models on
the GPU, builds the isolated candidate, and evaluates two held-out losses with
the official Python interpreter. Its outputs are in this directory.

## What the experiment measured

| Gate | Evidence | Result |
| --- | --- | --- |
| C++ replay fidelity | `validate.txt` | 10/10 loss replays; both cash balances and all 9 market inventories match at every checked pre-action state, with exact final cash |
| Broad late liquidation | `sell_screen.txt` | All tested start days/price thresholds decreased mean margin; 0/10 losses flipped |
| One-turn sale counterfactuals | `sell_oracle.csv` | 15,223 candidates; individual gains exist, but the GPU value model selected harmful actions on unseen episodes (`train_sell.log`) |
| One-turn purchase/hire counterfactuals | `order_oracle.csv` | 9,123 candidates; some single edits have large gains under the *fixed future tape* |
| GPU order bandit | `train_order_bandit.log` | CUDA used; 8 loss episodes for training, episodes `114405701` and `114540402` held out |
| Actual packaged-agent replay | `heldout_tape_eval.json` | `114405701`: margin -3,267 to -37,270 (delta -34,003); `114540402`: -8,303 to -8,303 (delta 0) |

The baseline packaged v2f reproduced every recorded action and the exact
official final cash on the two held-out tapes. The candidate changed 343 market
turns and 423 unit turns in episode `114405701`; the apparent C++ one-turn gains
did not survive the changed downstream trajectory. The opponent remained a
recorded tape in these tests, so even a positive tape result would not be a
closed-loop competition result. The candidate was rejected before a live
gauntlet because the exact loss regression was decisive.

## Pipeline for a real Sub 67 C++/GPU RL iteration

The older `rl/engine` PPO environment ports Submission 25. It cannot train a
Sub 67 residual honestly because option 0 there is a different policy. To
continue this work, make the training loop evaluate its *own* future actions:

1. Freeze `build/v2f/main.py` and expose the exact C++ simulator through a
   batched state/action API. Run Sub 67's network in GPU batches and decode its
   current legal unit and market actions for each C++ state. Require emitted
   actions, cash, inventory, and final margin to match the frozen Python build
   on replay traces before learning. This is the missing policy-parity gate.
2. Train a small residual actor/value head whose default is **keep v2f**.
   Start with one market edit per day around wheat input, seed, animal purchase,
   and late sales; add coordinated unit edits only after market edits validate.
   Use full-episode candidate-minus-v2f margin and win/loss outcome on matched
   seed, seat, and opponent as reward. The C++ one-turn oracles here can warm
   start the head, but must not be treated as final reward.
3. Include the ten historic loss seeds as a diagnostic curriculum, with whole
   episodes excluded from fitting for a first holdout. Add fresh, disjoint seeds
   and both seats against callable current opponents and old submissions. Use
   recorded opponent tapes for cheap screening only.
4. Package the GPU-trained residual into an isolated Python candidate and run
   the official interpreter: exact historic loss tapes, then matched live
   opponent games, then disjoint both-seat holdout. Promote only if loss flips
   persist without old-submission regressions or runtime failures.

The code in this pilot implements the C++ replay/branch data and GPU bandit
warm-start stages. It does **not** implement the Sub 67 policy-parity C++/GPU
rollout loop or PPO. The failed bandit is evidence that this missing on-policy
loop matters, not a winning agent.
