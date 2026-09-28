# Sub 67: DSM behavioural clone

The [opponent-detail feature pilot](validation/oppdetail160.md) reused 160 archived DSM tapes and did not improve reliably over frozen v2f. It is experimental and not promoted.
The [coordination residual pilot](validation/coord_residual.md) tested full and fertilizer-only unit coordination in closed-loop games. Neither improved win rate reliably; v2f remains frozen.

A closed-loop, per-unit imitation of DSM (the #1 team), trained on 1,630 of DSM's ladder games (15 submissions, 09-21 to 09-27).

## Pipeline

| step | tool | notes |
|---|---|---|
| pull | `scratch/dsm_bc/pull.py SUB...` | seed + both seats' actions per game (`scratch/dsm_bc/tapes`) |
| dump | `tools/dump.py [workers]` (`S67_DATA=data2` for v2 features) | exact fastsim replay; a game is kept only if its money matches the record (1644/1644 seat-games) |
| train | `tools/train.py NAME epochs width blocks` | GPU, about 2.5 min/epoch; hold-out = ep % 20 == 0; writes `models/NAME.{pt,npz,json}` (json = market thresholds) |
| calibrate | `tools/calib.py SRC DST` | thresholds for a checkpoint snapshot |
| build | `tools/build.py NAME MODEL [STYLE] [MASK] [TAU]` | single-file `build/NAME/main.py`, float16 weights in base64, about 5.6 MB |

Model (`tools/train.py`, numpy mirror `src/net.py`):
- **Trunk:** a residual CNN (width 128, 6 blocks) over the 10×10 farm. Tile class and opponent tile class are embedded; 12 numeric tile channels.
- **Global vector:** hour, day, cash, shed, seeds, prices, market inventory, shops, DSM-submission style, and goods carried.
- **Unit head:** the trunk feature at the unit's tile, pooled trunk, globals, unit index and inventory → 47 action tokens.
- **Market head:** 21 order keys × 18 count buckets.

Agent (`src/agent.py`):
- Legal-op mask.
- PLANT capped at the seeds in stock (the engine's atomic PLANT check would otherwise void every PLANT of that crop).
- Market keys fire when P(count > 0) exceeds a per-key threshold calibrated to DSM's held-out rate.
- SELL is clamped to shed stock **plus goods placed or dropped at the shed this turn**. DSM sells the same turn it delivers.
- The last-day dump sells everything from step 714.

## Results (2026-09-27)

| test | v1e9 | v2f |
|---|---|---|
| fidelity: DSM's worlds vs the recorded opponent (8 hold-out games of sub 56541087; DSM made $109.2k) | $115.2k | $124.0k |
| vs sub 66, 12 seeds × 2 seats | 24/24, +$12.5k | 24/24, +$19.6k |
| field, 12 seeds × 2 seats each | 120/120, +$13.4k (sub 58, cha22, herd_safe, pop_robust, v57) | 72/72, +$21.7k (sub 58 +$19.6k, cha22 +$22.4k, pop_robust +$23.3k) |
| v2f vs v1e9 | | 22/24, +$7.0k |
| DSM proxy (pdF24, 100 recorded worlds; sub 66: −$10.6k, 5 wins) | +$11.1k, 76/100 | **+$16.4k, 93/100** (paired +$5.3k ± 0.9k over v1e9) |

The first build lost everything, finishing on $0. The two fixes that mattered were the threshold calibration (BUY_LAND never fired with argmax) and the sell-arrivals clamp (the clone hoarded milk and wool). With both, a 2-epoch model went from $0.1k to $75.6k in DSM's worlds.

v2f (`build/v2f`, model `v2`: data2 features, width 128, 6 blocks, 16 epochs, style 14 = DSM sub 56606993) is the candidate. It is not uploaded; uploading is the user's call.
v2f was uploaded as ref 56619169. After 26 ladder games it had 24 wins and a +$31.2k mean margin. Sub 66 at 26 games: 23 wins, +$10.5k.

**v3f** (model `v3`: data2, width 160, 8 blocks, 20 epochs, style 14):

| test | result |
|---|---|
| vs v2f | 17/24, +$1.2k ± 0.8k |
| vs sub 66 | 24/24, +$25.3k |
| field | 72/72, +$23.6k (paired with v2f: +$2.2k ± 1.1k) |
| DSM bench | +$17.2k, 92/100 (paired with v2f: +$0.8k ± 0.7k) |

**Land styles refuted** (`validation/land1.jsonl`). v2f never buys SE because DSM's latest sub doesn't. Forcing older 3-quadrant DSM styles does worse:

| style | vs v2f | vs sub 66 |
|---|---|---|
| 10 | 2/24, −$12.7k | +$5.6k |
| 13 | 5/24, −$1.8k | −$4.9k |

**v4f** (model `v4`: data4 = top-20 teams, 4,890 seat-games, style = team rank with DSM = 0; width 160, 8 blocks, 12 epochs; built with style 0), `validation/h4.jsonl`:

| test | result |
|---|---|
| vs v2f | 9/24, −$1.0k ± 0.8k |
| vs v3f | 10/24, +$0.0k ± 0.9k |

Most seat-swapped pairs finish with identical money, so there are about 12 independent games per opponent and the ± understates the noise. Day-10 cash is lower than the opponent in 20 of 24 seeds. v4f is no better than v2f or v3f. **Style swap** (`validation/sw4.jsonl`, 6 seeds × 2 seats vs v3f): v4 uses the style slot, so it is not averaging the teams. At style 0 (DSM) the margin is +$0.6k, 6/12. At style 8 it is −$6.0k, 1/12; at style 15, −$10.6k, 0/12; at style 3, −$119k, 0/12. Styles 8 and 15 earn more own money than style 0 but lose on margin.

**v4df** (model `v4d`: v4 fine-tuned on data4 DSM rows only, `S67_STYLES=0 S67_INIT=v4 S67_LR=5e-4`, 6 epochs; built with style 0), `validation/h4d.jsonl`:

| test | result |
|---|---|
| DSM hold-out | unit loss 0.228 (v3: 0.247); other metrics the same as v3 |
| vs v2f | 11/24, −$0.7k ± 0.8k |
| vs v3f | 20/24, +$1.7k ± 0.4k (paired with v4f: +$1.7k ± 1.0k) |

This is not transitive: v3f beats v2f, and v4df beats v3f but not v2f. None of the v2f/v3f/v4df margins are clearly different from zero on 12 independent worlds.

**Unit coordination (`COORD`, opt-in; `build.py NAME MODEL STYLE 1 1 1`).** The engine applies a player's units in order (farmer, hand 1, ...), but the clone checked every unit against the start-of-turn state. Units stacked on one tile therefore all claimed the same fertilizer, harvest, feed or care. In one v4d game, 73 of 3,950 non-move ops (1.8%) were engine no-ops. With `COORD`, units choose in engine order against a working copy of the tiles, and two extra masks apply: no re-fertilizing a plant whose boost already runs to day + 2, and no DROP that would overflow the shed. Every row is 12 seeds × 2 seats vs v3f (v3 weights, style 14):

| variant | file | wins | margin |
|---|---|---|---|
| tiles + shed (PICKUP / DROP / PLACE simulated) | co1.jsonl | 0/24 | −$41.8k |
| units whose pick was taken stay on their tile | co2.jsonl | 0/12 | −$60.9k |
| tiles incl. animal PLACE | co3.jsonl | 0/24 | −$88.9k |
| **tiles, animal PLACE untracked (current `COORD = 1`)** | co4.jsonl | 14/24 | **+$1.1k ± 0.7k** |
| `COORD = 0` rebuild (control) | co2.jsonl | 11/12 tied | $0 |

v4d with the shed-simulating version (v4dc) lost to both v2f (−$4.4k) and v3f (−$4.7k). A single seed can swing tens of thousands on a change touching less than 1% of unit actions, so a 3-seed split is not evidence. On one seed the two masks changed nothing. The current version is not significant at 12 worlds, so it stays off by default until it clears the field and DSM bench.

**Review fixes (2026-09-28):** `train.py` sizes `gproj` from the dataset (it had failed on data and data2). `fidelity.py` no longer pads with training games; the fidelity row above is now its 8 hold-out games.

**v2xf: collision labels relabelled in training.** `S67_DATA=data2x S67_NSTYLE=16 S67_RELABEL=1 tools/dump.py 8` checks each DSM unit action with the engine's own `_apply_unit_action`, in engine order on a copy of the farm. Actions the engine turns into no-ops become PASS: 63,495 of 12.07M unit labels. A replay with the relabelled actions reproduces DSM's recorded money exactly, and every other array is byte-identical to data2. DSM itself wastes about 1.6% of its non-move ops. `v2x` uses the v2 recipe (width 128, 6 blocks, 16 epochs) and is built as `v2xf` (style 14). Engine no-ops in two games vs v3f fall from 71 and 54 (v2f) to 28 and 20. Results in `validation/rl1.jsonl`:

| test | result |
|---|---|
| vs v2f | 10/24, −$0.4k ± 0.7k |
| vs v3f | 12/24, −$0.5k ± 0.5k |

The model plays cleaner but no stronger.

**Fast tests: `tools/bgauntlet.py`** (same CLI and rows as the gauntlets, 6 procs × 8 threads by default). Worker processes play games as threads on the bare interpreter. The clone's numpy net was about 94% of a game; it is replaced by a stub, and one GPU forward per build serves every waiting game (full fp32, TF32 off). 48 clone games take 101 s, against 13.3 min with `submission_53/tools/gauntlet.py`. 45/48 games reproduce the numpy path's money exactly; the rest diverge after near-tie flips. `--parity REF.jsonl N` checks this. `gauntlet_fast.py` now pins one BLAS thread per worker: OpenBLAS threading made conv3 2.5× slower (8.9 → 3.6 ms).
