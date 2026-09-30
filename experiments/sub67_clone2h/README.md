# Sub 67 two-hour clone experiment

Upload `sub67_clone2h_bundle.zip` to `MyDrive/kagg_s67/`. Open `sub67_clone2h_colab.ipynb`
in Colab, select the requested GPU runtime, and Run all. No credentials are included or required.
The GPU and CPU counts are detected at runtime; the notebook keeps Colab's installed CUDA Torch.
Pinned engine dependency: `kaggle-environments==1.32.7`, matching the local snapshot.

The notebook freezes the worker_hybrid parent, 185 MMPQ / 333 Victor seat-games,
original mmL / vicT / R4 / dsmT_R4a packages, and 121 compact MMPQ post-data6 worlds.
Episode identities, dataset files, source code, packages, and replay sources have SHA256 hashes.
No teacher audit episode may occur in either training dataset. Both seats share a split.

MMPQ is the teacher. The default trains MMPQ only; Victor data is retained for optional separate work.
All three arms start from the original worker_hybrid parent, style 0, seed 0, lr 1.25e-4:

| Arm | Unit loss | Market loss |
| --- | --- | --- |
| long | ordinary CE | ordinary CE |
| market | ordinary CE | positive-target entries weighted 4x |
| turn | mean unit CE within each turn, then mean over turns | ordinary CE |

No arm uses label smoothing. Every arm gets up to 18 epochs, cosine LR, and patience 4.
Training is round-robin by epoch, with identical shuffled turn order for each arm.
Episodes unseen anywhere in the parent's corpus are hash-sorted within each teacher submission,
with 15% used for calibration, 15% for selection, and the remainder for training.
All parent-exposed episodes are confined to fine-tune training. Both seats share the episode split.
Market thresholds follow the existing calibration-only positive-rate method.
Selection minimizes the fixed sum of per-turn unit error, nonzero market bucket error,
and false-positive inactivity error on internal validation. Thresholds are not fitted on that validation.
Best checkpoints are retained, including the calibrated parent if training never improves the selection score.
The late-phase fidelity report covers days 20-29; individual market keys also report missed/extra actions.
These selection metrics use unmasked unit argmax and calibrated market buckets. They do not claim
exact runtime action fidelity: masking, quantity conversion, order reconstruction, and final liquidation
are covered only by exported full-game audits. Reporting includes whole-unit-turn and joint-turn accuracy.

The 121 teacher worlds are an external fidelity audit already examined in earlier work.
They are excluded from training, calibration, and checkpoint selection, but are not a new unseen holdout.
The selected MMPQ model, original mmL, and R4 are compared on every identical teacher-seat world.
Rival cash changes are reported, because recorded actions may become infeasible after a clone changes prices.
Low rival cash means cash below $40k, not a proven runtime crash. `representation_audit.json` measures
exact market-list and aggregate-quantity reconstruction with the inherited bucket vocabulary.
This audit ignores shed clipping, so it describes information loss, not a simulation counterfactual.

Live screening uses fresh hashed seeds, both seats, callable R4 and dsmT_R4a opponents,
and matched R4 / original team-clone baselines. Confidence intervals resample seed clusters after
averaging both seat deltas. Reports require both seats to include a seed in the paired interval.
GPU batching uses FP32 without TF32; original baseline packages retain their frozen precision.
New packages use FP32 NumPy weights and raise inference exceptions during research.
Tiny official framework NumPy checks record errors, timing, calls, status and turn count.
Neither this small runtime check nor wins against our lineage establish field performance.
Victor has internal imitation/live screens only: no external Victor-seat audit is included.

Default stage caps are 60 min training (including calibration/export), 20 min teacher-world pin,
25 min live, 5 min official NumPy, plus 10 min startup/report/export reserve. Actual throughput
and availability decide completeness. A cap terminates the subprocess group and preserves completed
rows / the last completed training epoch. Partial training epochs are discarded.
Rerun with the same RUN_TAG to resume. Every invocation has its own wall-clock cap.
Change the tag when changing inputs or configuration. Inputs are immutable per result directory.

Results persist in Drive. `report.json` records expected and successful key coverage, runtime errors,
paired margins, teacher cash gaps, rival cash gaps, and seed-clustered intervals.
All candidates remain **experimental_not_promoted**. Promotion requires wider live opponents,
disjoint holdout seeds, NumPy/official confirmation, and consistent paired gains.

Local verification: `python -X utf8 experiments/sub67_clone2h/train.py --out <new-directory> --teams mmL
--epochs 1 --batch 16 --minutes 3 --smoke`. This exercises real tensors, backward, calibration,
checkpoint selection, full-precision export, and Torch/NumPy parity; it is not training evidence.

Rebuild frozen inputs: `python experiments/sub67_clone2h/build.py`. The raw replay inputs are read-only.
The bundle contains project code and model/data artifacts only; no API keys or SSH configuration.
