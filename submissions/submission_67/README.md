# Sub 67: DSM behavioural clone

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
| fidelity: DSM's worlds vs the recorded opponent (16 hold-out games of sub 56541087; DSM made $121.2k) | $128.2k | $135.3k |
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
