Open `sub67_worker_vit_colab.ipynb` in Colab, choose an A100 or larger GPU with high system RAM, and Run all.
The notebook embeds all source and reuses the existing `MyDrive/kagg_s67/data4.zip` plus the four existing
`opponents/{vit,v4df,v2f,v4f}_main.py` files. No new data upload or replacement of the previous notebook is required.

The sweep tests five arms:

| Arm | Hypothesis |
|---|---|
| tile_vit | Matched control: 100 tiles plus global token |
| worker_vit | Explicit worker position, identity and inventory tokens improve decisions |
| tile_hybrid | Two local convolutions improve spatial features before attention |
| worker_hybrid | Local spatial features and worker tokens complement each other |
| worker_small | Width 128 / four layers retain strength with lower inference cost |

The other models use width 256 / six layers. All use the same cross-entropy objective and parallel unit heads.
An ordered action decoder, temporal history and offline RL are not included in this first sweep.
The tile control includes unused worker-token parameters to keep common initial weights identical to worker_vit.
Allocated parameter counts therefore slightly overstate its effective capacity.

Both control and candidates correct the AMP scope and independently initialize transformer layers.
They train on `ep % 20 != 0`, calibrate DSM thresholds on `ep % 40 == 0`, and report DSM replay accuracy on
`ep % 40 == 20`. The notebook evaluates the frozen existing ViT package as an additional reference because
the matched control's corrected recipe differs from the old training recipe.

Defaults: 12 epochs for every arm; eight development seeds and sixteen disjoint holdout seeds; both seats;
four opponents; four CPU game workers. The holdout evaluates only the best complete development candidate,
the tile control and the frozen reference. The full sweep can take many hours and multiple sessions.
Progress reports measured throughput and ETA. Reduce epochs with a new RUN_TAG for a pilot.
QUICK=True is a tiny-model, tiny-data plumbing check and cannot support a strength claim.

Results persist in `MyDrive/kagg_s67/runs_entitybc/<RUN_TAG>/<data-hash>/`:

- `*.ckpt`: resumable epoch checkpoints; `*.pt`: final trainable checkpoints.
- `*.manifest.json`: dataset, source, configuration and environment identity; incompatible resumes fail clearly.
- `*.json` / `*.log`: training metrics and progress, plus separate style-specific calibration.
- `packages/<arm>/main.py`: self-contained NumPy policies.
- `parity.json`: sampled PyTorch/NumPy and packaging checks.
- `development.jsonl`, `selection.json`, `holdout.jsonl`, summaries and frozen-reference comparison.
- `review_results.zip`: metrics, logs and selected packages, automatically offered for download.

All games use the exported NumPy files and the unmodified installed interpreter (pinned kaggle-environments 1.32.7).
Invalid games and incomplete seat pairs are excluded, and uncertainty is clustered by seed across opponents.
The one-second action limit remains in place; actual competition-hardware runtime still requires verification.
Selection is frozen before holdout and no model is automatically promoted or submitted.

The dataset archive is fingerprinted and verified on extraction. The notebook embeds its own frozen feature/decoder
sources and does not depend on whatever is currently in Drive's src folder. The source bundle deliberately excludes
the already-uploaded dataset and opponents.

Local verification: `python experiments/sub67_entitybc/smoke_test.py --games`.
Regenerate notebook and bundle: `python experiments/sub67_entitybc/build_notebook.py`.
`base_bc.py` is an isolated copy of the previous sequence-BC module, with metadata, host-grid transfer and AMP fixes.
Only its data/feature helpers are used by the new trainer; the original experiment and incumbent builds remain unchanged.

Status: prepared experiment; local smoke validation is separate from Colab training or policy promotion.
