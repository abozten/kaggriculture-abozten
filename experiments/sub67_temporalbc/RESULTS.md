# Frozen worker-ViT temporal attention: local result

Status: **experimental, not promoted**. The 64-turn causal attention head did not show a reliable advantage over the matched stateless head or the frozen parent.

The parent is the completed 12-epoch `worker_vit.pt` from `../sub67_entitybc/worker_tokens/1bd911a1879498de/`. Its spatial encoder remained frozen. We cached its worker embeddings and turn summaries for 228 training, 16 calibration, and 16 validation seat-games from data4. The two new heads started from the parent's trained action heads and trained for two epochs on the same 50,000 turns per epoch, in the same order. Temporal used two causal attention layers of width 128, four heads, and the current plus previous 63 observation summaries. It used no demonstrator previous actions. The parent and both candidates used the same market thresholds in games.

On the same 4,096 held-out DSM turns, the exact market-turn accuracy was 74.34% for the frozen parent, 73.97% for stateless, and 73.93% for temporal. Unit accuracy was 94.12%, 94.10%, and 94.11%, respectively. The causal check confirmed no effect from future turns or a prior game, and a measurable effect from the preceding turn.

Actual full games used three seeds, two opponents (`vit2` built from the saved `vit2.pt`, and frozen `v4df`), both seats, and all three heads: **36 valid games, zero invalid**. These are local Torch/CUDA policies using the frozen weights and the same legal-action decoder. Differences below are candidate coin margin minus reference margin, paired by opponent, seed, and seat. The intervals bootstrap the three seeds, averaging seats and opponents within each seed.

| Comparison | vit2 mean | v4df mean | Pooled mean | Pooled 95% interval |
|---|---:|---:|---:|---:|
| Stateless vs frozen parent | +320 | −1,664 | −672 | [−10,116, +4,836] |
| Temporal vs frozen parent | −448 | −1,090 | −769 | [−9,216, +3,928] |
| Temporal vs stateless | −768 | +574 | −97 | [−1,854, +900] |

The older `vit` arm is a separate diagnostic. On one seed and both seats, temporal gained an average +1,331 coin margin over stateless, but that result did not carry to `vit2`. The older opponent must not be labeled `vit2`.

The local screen is small and the seed effects are large. On vit2 seed 3, the frozen parent won by +11,959 coins in both seats, while both trained heads finished near zero. These results give no basis to promote temporal attention. A larger, disjoint packaged-agent holdout would be needed before any policy change.

Artifacts: `run_worker_temporal_v1/report.json` (imitation), `causality.json`, `games_vit2_v4df.jsonl` (full games), and `comparison.json` (paired summary). The `gauntlet.py` run is resumable for more seeds. The worker-ViT checkpoint and existing submissions were not modified.
