# Sub67 opponent-detail feature pilot (2026-09-28)

**Status: rejected for promotion.** The frozen v2f build remains the incumbent. The best isolated candidate is `build/oppdetail160_e1_v2tau/main.py`; it was not uploaded.

The existing grid gives the model the opponent tile class but no opponent tile age, held yield, or production timing. This pilot appends 27 global features: per-product counts of opponent productive tiles, their held yield, and scheduled production events in the next two days. All fields come from the public observation. `S67_OPP_DETAIL=0` keeps the original encoder and build layout.

`S67_LIMIT=160` sampled DSM tapes evenly across the archive. One tape held DSM in both seats, so the result is 161 seat games. All 161 exactly reproduced the recorded final money. On an overlapping episode, the original 168 global inputs, grids, unit labels, and market labels matched `data2` exactly. The 27 new inputs were appended, and the v2 model's global projection was widened from 168 to 195 with zero new columns before fine-tuning. Only four sampled games were in the existing `ep % 20 == 0` imitation holdout, so that loss is a weak selection signal.

Both candidates use the v2 market thresholds, avoiding recalibration from those four holdout games. The serial runner uses the game's official interpreter and packaged agents; it was needed because Windows multiprocessing pipe creation returned `WinError 5` in this workspace.

| Candidate | Fine-tune | vs v2f, 12 seeds x both seats | Mean candidate margin | Approx. 95% interval across 12 paired seed means |
|---|---:|---:|---:|---:|
| `oppdetail160` | 6 epochs | 9/24 | +$117 | -$1,094 to +$1,329 |
| `oppdetail160_e1` | 1 epoch | 13/24 | +$159 | -$1,309 to +$1,627 |

The two seats often produce similar outcomes, so the interval uses 12 seed means rather than treating all 24 games as independent. Neither candidate shows a reliable win-rate or margin gain. The six-epoch model's imitation holdout unit loss also rose from 0.200 after epoch 1 to 0.209 after epoch 6. The pilot stopped at the incumbent gate; it was not screened against old submissions or current ladder opponents.

Evidence: `data_oppdetail/index.jsonl`, `models/oppdetail160*.log`, `oppdetail160_vs_v2f_12.jsonl`, and `oppdetail160_e1_vs_v2f_12.jsonl`. Replay data, model files, and game JSONL are local artifacts; the code changes and this report are the reviewable source.

To reproduce the bounded experiment in PowerShell:

```powershell
$env:S67_DATA='data_oppdetail'; $env:S67_NSTYLE='16'; $env:S67_OPP_DETAIL='1'; $env:S67_LIMIT='160'
python submissions/submission_67/tools/dump.py 1
$env:S67_INIT='v2'; $env:S67_LR='0.0002'
python submissions/submission_67/tools/train.py oppdetail160_e1 1 128 6
$env:S67_TAU_MODEL='v2'
python submissions/submission_67/tools/build.py oppdetail160_e1_v2tau oppdetail160_e1 14 1 1 0
python submissions/submission_67/tools/serial_bgauntlet.py submissions/submission_67/validation/oppdetail160_e1_vs_v2f_12.jsonl s67_oppdetail160_e1_v2tau s67_v2f 12 978421
```
