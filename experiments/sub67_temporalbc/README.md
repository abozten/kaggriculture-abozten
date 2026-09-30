# Worker-ViT causal history screen

The completed local findings are in [RESULTS.md](RESULTS.md). No candidate was promoted.

`run.py` uses the completed 12-epoch `worker_vit.pt` in `../sub67_entitybc/worker_tokens/1bd911a1879498de/`. It freezes the spatial encoder and extracts worker embeddings plus one observation summary per turn from 260 complete, episode-disjoint data4 seat-games. All output stays in `run_worker_temporal_v1/`.

The stateless and temporal heads start from the same trained worker-ViT action heads, see the same 50,000 training turns in the same order per epoch, and train for two epochs at the same learning rate. The temporal arm adds a 2-layer, 4-head, width-128 causal transformer over the current and previous 63 observation summaries. Both arms train their action heads. No expert previous actions enter the history. The window is left-padded at the beginning of each game, and only the current turn is scored. The encoder is frozen throughout.

Run locally with CUDA:

```powershell
python experiments/sub67_temporalbc/run.py --epochs 2 --samples 50000
python experiments/sub67_temporalbc/check_causality.py
python experiments/sub67_temporalbc/gauntlet.py --max-games 12
```

`report.json` compares the frozen parent and both trained heads on the same 4,096 held-out DSM turns. `causality.json` checks that changing a future turn or a previous game cannot affect a prediction, while changing a prior turn of the current game can. `games_vit2_v4df.jsonl` contains actual paired 720-step games against frozen vit2 and v4df opponents; its companion report summarizes valid games only. The separately labeled `games.jsonl` contains a completed six-game screen against the older `vit` arm. A 12-game vit2/v4df screen covers one seed, two opponents and both seats. The game runner is resumable: increase `--max-games` to continue with more seeds. These are experiments, not promoted agents.

The cached features are float16 for space; all three heads consume that same cache. Games use the same frozen spatial weights and market thresholds. The local game wrapper uses Torch/CUDA, and is meant for testing here, not Kaggle submission.
