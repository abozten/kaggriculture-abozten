# Sub 61 study: how exactly must a generated plan match the shops?

Status: **research only, nothing built for submission.**

Question: the DSM foresight tape (sub 59 `pdF24`, DSM's own tape + feed guard) beats sub 58 by +$10.9k when the world's shops match the tape, and by +$0.0k when shops 4-6 are random (sub 59 depth run). Before building a search/distillation "plan generator" for shop histories DSM never saw, measure how precise such a plan must be, and where the value sits.

## Shop sensitivity (`tools/shopsens.py`)

The same 100 recorded worlds (`submission_59/runs/px_pick.json`) are replayed with pdF24 in DSM's seat and sub 58 (`xtb_ridge4`) in the other. Only shops 4-6 (days 12, 15, 18) are rewritten. Shops 1-3 are recorded and shops 7-8 are the K=6 run's decoys. Weeds use the CRN stream. `base` reproduces sub 59's `dp_6` run to the dollar on all 100 games.

| Variant | Shops 4-6 in the world | Margin vs sub 58 | Wins | vs base |
|---|---|---|---|---|
| base | as recorded | +$10.90k ± 1.30k | 96 | — |
| perm | same shops, different order | +$9.25k | 92 | −$1.65k ± 0.34k |
| near | each → most demand-similar other shop | +$7.33k | 85 | −$3.56k ± 0.60k |
| s6 | shop 6 → unrelated shop | +$8.45k | 83 | −$2.44k |
| late | each arrives one reveal late | +$6.38k | 80 | −$4.51k |
| early | each arrives one reveal early | +$6.05k | 78 | −$4.84k |
| s5 | shop 5 → unrelated shop | +$5.93k | 76 | −$4.96k |
| s4 | shop 4 → unrelated shop | +$4.27k | 72 | −$6.62k |
| far | all three → unrelated shops | −$0.35k | 54 | −$11.24k |

"Unrelated" means zero overlap in non-wheat demand. "near" uses cosine ≥ 0.5 on the non-wheat demand vector (for example ICE_CREAM ↔ SMOOTHIE, BAKERY ↔ BRUNCH).

**Reading.**
- The value is smooth in the shop sequence. The right shops in the wrong order keep 85% of it. Similar-demand shops keep 67%. A one-reveal timing error keeps about 57%.
- Earlier slots matter more (s4 > s5 > s6), and the three slots are not additive (their sum is −$14.0k vs −$11.2k for all three).

**Nearly all of it is the YARN_STORE.** Loss vs base, split by the change in yarn count among shops 4-6:

| Variant | Yarn added (n) | Yarn lost (n) | Yarn unchanged (n) |
|---|---|---|---|
| far | −$18.0k (33) | −$15.0k (23) | −$4.2k (44) |
| s4 | −$16.9k (17) | −$12.4k (15) | −$2.8k (68) |
| s5 | −$10.0k (28) | −$6.0k (21) | −$1.8k (51) |
| s6 | −$7.2k (21) | −$3.3k (18) | −$0.5k (61) |

- **Yarn lost** (the tape built DSM's d12 herd for a yarn store that never came): own money falls (s4: own −$10.6k).
- **Yarn added** (a yarn store the tape did not plan for): sub 58's wool captures the demand (s4: opp +$10.5k, own −$6.3k).
- The sub 59 depth ledger already showed that the tape sells identical units in both worlds, so the edge is entirely price.

**Coverage.** Among the 915 DSM tapes, 8 of the 100 worlds have any other tape with the same shops 1-3 and the same multiset of shops 4-6 (17 of 100 have none even for exact shops 1-3). The library cannot supply matched plans even with foresight, so a generated plan would be needed. But most of the value is one decision: sheep herd size given the yarn stores.

## Cheapest splice: yarn edits on the tape (`tools/mkvar.py`) — refuted

The cheapest vehicle keeps the tape executor and edits only the herd. It uses sub 59's rte yarn layers, with the tape's own recorded shops as `tape_shops`:
- **annex:** an extra hand runs 6/3/1 new sheep when a yarn store opens at shop 4/5/6 that the tape's world did not have. `annex_econ` sizes it on projected own wool profit.
- **yarn_skip:** drop the tape's `BUY_ANIMAL SHEEP` once the tape's world had more yarn stores than ours.

Builds clone pdF24 with the current `rte.py` spliced in, because pdF24 predates the annex code. The control `pdG24` (current code, feed guard only) reproduces pdF24 on all 100 base games.

Paired against plain pdF24 in the same worlds:

| Variant | s4 worlds | far worlds | Base worlds |
|---|---|---|---|
| YS (skip only) | −$1.30k ± 0.49k | −$1.34k ± 0.31k | −$0.01k |
| AN0 (annex, no sizing) | −$1.56k ± 0.47k | −$2.98k ± 0.57k | 0 |
| AXE (annex sized + skip) | −$1.60k ± 0.52k | −$1.82k ± 0.38k | −$0.01k |
| AX0 (annex + skip) | −$2.86k ± 0.65k | −$4.17k ± 0.58k | −$0.01k |

No variant flips a single game in our favour. Each edit loses in exactly the worlds it targets (s4):
- **Yarn added, annex:** own −$7.9k, opp +$1.2k, margin −$9.2k (n=17). The rancher is about the 13th hire of the day (fib ≈ $233/day). Sheep and feed are paid up front, and sub 58's wool keeps the price down. Sizing (AXE) declines most of these worlds and loses less (−$1.8k).
- **Yarn lost, skip:** own −$1.9k, **opp +$6.7k**, margin −$8.6k (n=15). Our wool glut was holding sub 58's wool price down, which is the mirror-supply externality again.

## Answer

- The prize is real, smooth and narrow. Matching the plan to shops 4-6 is worth about $11k/game vs sub 58, and most of it is the sheep herd vs yarn stores.
- A plan generator would not need exact foresight. Right shops in any order keep 85%; similar shops keep 67%.
- It cannot be delivered as edits to a DSM tape.
  - Adding a herd after the fact costs more in labor than it earns.
  - Removing one hands the rival its wool price.
  - The 915 recorded tapes cover 8% of worlds on a shops-1-3 + multiset-4-6 key.
- Realizing it needs a closed-loop planner that builds the herd into the day-12+ labor plan. That is the farm.py path, whose perfect-executor oracle still loses to sub 58 by about $4k (sub 52 §10.2).
- An offline search teacher or distilled "AF-Kagg" model would only choose the target. The executor that has to deliver it is the missing piece, so building the teacher first is not justified.
