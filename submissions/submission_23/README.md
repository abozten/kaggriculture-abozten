# Submission 23 — V38 with the RL sale-timing policy

Ahmed Berat Özer's V38 (Apache-2.0, notices retained) with submission 22's trained
sale-timing policy applied through `rl/v37_to_policy.patch` (it applies cleanly;
V38 keeps V37's 13 route tapes). With every knob at its default the patched file
reproduces V38 exactly ($0 on every test seed). `policy_cpp.txt` is the table
(`rl/policy_x_it1200.txt`).

## Why: the counters to the public line are feed-skipping V38 clones

Submission 22 went 86–9 over 96 ladder games (live score 2543.4, still rising).
Its 9 losses and 6 narrowest wins were downloaded, converted to C++ traces
(`rl/replay_to_trace.py`, exact: C++ margin = recorded margin on all 15) and
scanned (`rlsim scan`).

Five of the losses are near-mirrors. Actions are identical for the first 288
steps, and the first divergence is at step 293–299, where the sale layer starts.
The difference is production, not sale timing: they produce about a third less wool
and milk and sell the wheat they save.

| loss | our wool | their wool | our milk | their milk | wheat sold us/them |
|---|---|---|---|---|---|
| Shadowfishes −3,467 | 161 @ $40 | 101 @ $60 | 245 @ $43 | 160 @ $62 | 381 / 495 |
| ElephtAI −2,012 | 161 @ $60 | 110 @ $79 | 245 @ $39 | 180 @ $47 | 382 / 478 |
| Grzegorz Sionkowski −1,947 | 161 @ $40 | 101 @ $60 | 245 @ $32 | 185 @ $37 | 355 / 438 |

This is V38's selective-feed rule. Sub 22 was flooding crashed animal markets:
its day-20+ wool sold at about $3 a unit.

## Results

**Real ladder opponents** (`league_harness/ladder_eval.py`). The opponent is its
recorded tape on the episode's own seed. Sub 22 reproduces its recorded margin
within $25 on all 15 games.

| | sub 22 | **sub 23** | V38 | V37 |
|---|---|---|---|---|
| wins / 15 | 6 | **13** | 6 | 4 |
| mean margin | −1,077 | **+326** | −452 | −1,759 |
| of sub 22's 9 losses, won | 0 | **7** | 1 | 1 |

Still lost: PrasadChopade213 (−8,094) and yf D (−655). Both are different lineages that
out-produce the V37/V38 plan from early on. Sale timing cannot fix that.

**Every submission we have made** (`rl/tournament.py`, 8 seeds × both seats):
**166/168 seeds won**. Sub 22 managed 158/168.

| vs | sub 23 | sub 22 |
|---|---|---|
| submissions 1–9 | 72/72, +$56k … +$125k | 72/72 |
| submissions 10–19 | 80/80, +$4.7k | 80/80, +$3.3k |
| submission 20 | 8/8, +$2,212 | 8/8, +$766 |
| submission 21 | 7/8, +$1,388 | 5/8, +$80 |
| submission 22 | 7/8, +$1,299 | — |

**28-seed duels** (`eval_v37.py`): 25/28 vs sub 22 (+$904), 25/28 vs V38 (+$1,504),
13/14 vs V37 (+$2,821), 12/12 vs twocoins (+$7,192), 11/12 vs sub 16 (+$3,948).

## Limits

* Ladder tapes are open loop. The fidelity gate shows they reproduce the games, but a
  counter that reacts to our timing is credited too generously.
* Retraining the policy on V38 traces changed it by +$11. The table has converged,
  so the next gains are in the production plan: the two remaining losses.
