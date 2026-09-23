# Submission 24 — submission 23 with an opening guard

Submission 23 (V38 plus the RL sale-timing policy) with one outer wrapper, `rl/opening/wrapper.py`.
From step 2 onward, play is unchanged.

## Why: PrasadChopade213 wins with the opening, not the farm

A V37/V38 farm spends a fixed $1,030 between step 3 and step 24. The three hires at step 25 cost
$1 + $1 + $2, so the farm needs $1,034 after step 2. If it's short, it plays the whole game with one
hand instead of three and loses by $11k to $39k.

The public 13/30/30 wheat wash leaves $1,031 against Prasad's 5/13/13 wash. Prasad won all of its big
games (+$13k to +$86k, 59 replays in `league_harness/dl_prasad`) against 13/30/30 openers, and almost all of those ended day 1 with one hand.

## What the guard does

Market orders are matched slot by slot in the engine, and the prices are deterministic.
`rl/opening/fast.py` is an exact replica of the first two turns, checked on all 121 opening pairs.

* **Step 1: buy 5 wheat, nothing else.** No opening we found, known or searched, pushes our step-2 cash
  below $1,052.
* **Step 2: answer the rival's opening.** The rival's cash and the wheat inventory after step 1
  identify its opening group, and each group gets a searched wash (`rl/opening/respond3.py`).
  Every wash keeps us at $1,046 or more against every plausible step 2. Unknown openings get no
  wash.

| rival opening group (fingerprint) | our step 2 | cash after step 2, us / them |
|---|---|---|
| 13/30/30, 13/13/13, 13-only, 50/49/12 … (2634, 9981) | buy 40, sell 80, buy 5 | 1066 / 1039 |
| 5/13/13 Prasad, 5/5/5 (2864, 9989) | buy 50, sell 50 | 1072 / 1027, starved |
| 7/20/60, 13/10/30 (3003, 9994) | buy 60, sell 60 | 1077 / 1026, starved |
| 43/20/22 (2976, 9993) | buy 70, sell 70 | 1082 / 1022, starved |
| B7 S2, B10 S10, 13/2/7, B53 S48 | searched washes | lead +$0 … +$38 |

The groups come from the known field plus 176 ladder seats pulled by `league_harness/monitor.py`
(the top 15 opponent submissions; 121 of those seats still open 13/30/30, and 6 of them were starved).
The search is `rl/opening/respond4.py`. Openings that share the 13/30/30 fingerprint but sell 8 on step 2 end $3
ahead of us. They can't be told apart after step 1.

## Live results (`rl/live_duel.py`, both seats)

| vs | sub 24 | sub 23 |
|---|---|---|
| Prasad proxy (V38 + 5/13/13) | 3/3, +$6,373 | 0/12, −$23,562 |
| V38 | 3/3, +$1,624 | 25/28, +$1,504 |
| sub 23 | 4/4, +$28 | — |
| sub 23 + 5/13/13 | 4/4, +$2,726 | 0/12, −$23,192 |
| twocoins / frontier / sub 16 | 4/4 each, $26 below sub 23 | 4/4 each |

Mirrors of sub 24 tie at $0. Tape evaluation isn't valid for opening changes, because the recorded rival's step-1 fills desync.

## Cash-threshold audit (`rl/cash_audit.py`)

Mirror games of sub 24 against itself tie at $0. One seat's cash is cut at the start of a day,
on seeds 100003, 107922 and 115841 for cuts up to $50, and on seed 100003 for larger cuts.

* **Cuts of $1–$50 from day 2 on** cost exactly the cut. There are no knock-on effects.
* **Day 1:** a cut above $25 fails all three hires and loses $17k–$69k. The opening guard protects this.
* **Days 2–3, 4 and 5–8:** hires fail below buffers of $150–200, $250–300 and $300–1,000 (0 hands; $17k–$196k lost).
  Rivals can only move our cash through early sales revenue, which is tiny, so these are not reachable in practice.
* **Days 9 on:** a $1,000 cut costs exactly $1,000.
* **Rejected guards:** hire orders first (−$3,275 in normal play) and a same-day hire retry (never triggers,
  because failed hires also remove the tape's hand actions).
