# Sub 60 study: can a different farm plan recover sub 58's losses?

Status: **research only, nothing built for submission.** `submission_58/dist/main.py` is unchanged.

## Answer

No farm plan available to sub 58 recovers its losses. Its 50 official losses split into two groups, and neither responds to a plan change:

- **38 losses to clones of our tape** (about −$98k in total). The rival's farm matches ours tile for tile through day 6 (distance ≤1 on all 120 clone games). The farms are identical, so these games are decided by sale timing, wheat washes and wool pacing, not by the plan.
- **12 losses to non-clones** (about −$113k in total). All of these rivals run a DSM-family plan. From day 1 their farm differs from ours on 7–20 tiles. At day 6 they have 8–12 strawberries, 6–12 melons, 2–5 cows and 3 sheep.

Against the non-clones, none of the plans tested below recovers the gap, including a route switch gated on detecting them:

| Plan change for non-clone worlds | Gain on the 420-world top-team bench (cross-validated) | Gain on sub 58's 17 real non-clone games (holdout) | Wins (base 5/17) |
|---|---|---|---|
| Best single route tape (rf107) | −$270 ± 463 | +$545 ± 1,175 | 6 |
| Best tape per shop pair | −$716 ± 433 | +$241 ± 871 | 6 |
| Ridge per tape on shops + rival day-6 farm | **+$446 ± 302** | +$238 ± 219 | 5 |
| Per-world oracle over 25 tapes (not causal) | +$4,362 | +$3,391 | 9 |
| DSM-tape library (sub 59 lib3F) from step 0 | not valid* | −$4.1k without istinetz** | 7 of 16 |

\* lib3F's tape library was built from the same DSM replays, so the bench leaks.
\** In the istinetz world the rival's recorded tape collapsed (rival −$64k), so that world is dropped.

Every fixed tape loses margin against sub 58's current day-6 table on the top-team bench. The best causal policy is worth about $300–450 a game and flips no losses. The oracle's +$3.4–4.4k is the most any choice among our tapes could give.

## Method

**Pinned replay** (`tools/pinned.py`). This replays a recorded world with our agent in one seat and the rival's recorded actions in the other.
- In the real engine, weeds on both farms and the shop draw share one daily RNG. A different plan of ours would therefore redraw the shops, and the rival's recorded reactions would stop fitting the game.
- The harness pins the recorded shop list and the rival's recorded weed spawns. Our weeds come from the real stream.
- Sub 58 in its own seat reproduces the official result to the dollar (checked in both seats).
- The rival is open loop and cannot react to us. Large plan changes can break its tape, as in the istinetz world.

**Non-clone gate** (`tools/gate_sig.py`, `tools/build_nc.py`). This counts tiles where the rival's layout differs from ours at step 143, ignoring weeds.
- Our own layout at day 2–6 depends only on seat.
- Clones score 0–1; non-clones score 8–20.
- `build_nc.py` builds sub 58 with the gate. In non-clone worlds it uses a different route table and leaves clone worlds unchanged. `nc107` matched `rf107` exactly in the DSM world.

**Benches.**
- `runs/top_rf.jsonl`: 420 top-team seats (210 replays from `replays/top` and `replays/dsm`; DSM, THIRD FARM CLUB, Mother-Goose, Vadim, Majkel, Artem, …) × base + 25 route tapes. That is 10,920 games with no errors.
- `runs/nc58_rf.jsonl`: all 17 non-clone sub 58 games × the same variants, plus lib3F.
- Cross-validation folds are split by rival team, and both seats of a replay stay in one fold (`tools/fit_nc.py`).

**Loss anatomy** (`tools/loss_anatomy.py`, `tools/gap_table.py`). Over the 47 losses in the original audit pull, net cash versus the rival:

| Item | Net cash vs rival |
|---|---|
| Strawberry | −$71k |
| Tomato | −$51k (we never plant tomato) |
| Wool | −$37k (yarn clones, sale pacing) |
| Carrot | −$33k |
| Melon | −$30k |
| Wheat | −$23k |

Our plan is fixed at 33 strawberries and 12 melons. Every tape shares the opening through step 143, so there is no earlier plan switch without writing new tapes.

## What this leaves

- Non-clone losses need a closed-loop plan that reacts to shops 4–6 (see the memories dsm-reaction-value and farm-reactor-delta), not a better choice among existing tapes.
- Clone losses are market-layer problems (sale horizon, wheat wash; see `submission_58/AUDIT_2026-09-26.md`).
- The only positive result is the gated ridge router, at +$238–446 a game with no flips. It is too small to justify a submission on its own.
