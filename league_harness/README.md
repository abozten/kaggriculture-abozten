# League-tape harness

An evaluation field built from real league episodes, replayed from the opponents'
own recorded action tapes. It exists because the two fields this repo had before
both mislead:

* the four **public agents** are the fused chassis's own tuning set, and a field
  you never lose to cannot rank you;
* **our own submissions** are same-lineage, so they tie at exactly $0 or rank
  backwards (submissions 10 and 18 tie on 6 of 20 seeds and return identical
  values from both seats).

A tape opponent has neither problem. Each cell is a real episode: the opponent's
recorded actions, on that episode's own seed and configuration, in the seat it
played. Validated by replaying the submission that actually played the episode
and comparing both sides to the recorded rewards — **71/71 exact, mean absolute
error 0**.

## Two things it taught, the hard way

**Mirrors lie about timing and about routes.** A sweep against submission 18
valued chassis route plan 12 at +$27,710 on one board. The league field scores
that plan −$20,851 with a 15% win rate. Two near-identical agents on the same
route tie at a few dollars, so any divergence reads as pure risk and the
incumbent looks safe by construction.

**Mean margin is not the objective.** Kaggle rates episode *outcomes*. A lever
that adds $20k to games already won and loses three by $200 gains on the mean and
loses on the ladder. Score on McNemar's over flipped outcomes — `outcomes.py`
re-reads any saved sweep that way.

Power matters: 40 cells could not resolve a $65-a-game effect (p=0.50); 71 cells
resolved the terminal-ramp sweep at p=0.999. If you need more, harvest more
losses.

## Building the field

    python fetch_eps.py 16 18      # episode lists for live submissions
    python harvest_live.py 16 18   # losses + narrow wins -> tapes in kaggle_logs/
    python gt_live.py              # the gate: must be exact on both sides

`fetch_eps.py` calls Kaggle's own episode service with the token already on the
machine. The filter is `submissionId`; a `teamId`-only request is rejected.
`build_tape.py` holds the one detail everything depends on: a replay records at
index *t* the action issued at step *t−1*, so the tape is `steps[1:]`. Playing it
unshifted runs the whole route a step late and costs 20-40% of the score.

## Measuring

    python eval_field.py                                   # rank candidates
    python field_sweep.py --var KG_HARVEST_FRAC --values base,0.25
    python screen.py --arms "base:|off:KG_FRONTRUN=0"      # several at once
    python chassis_field.py                                # which chassis
    python outcomes.py <saved>.json                        # rescore on outcomes

Diagnostics: `endgame.py` (where in the game a loss is made), `leak3.py` (every
path that destroys stock), `field_plans.py` (route tapes), `tape_fidelity.py`.

## Known limits, neither hidden

* **A tape cannot react.** Anything that would have provoked a different response
  is credited too generously. This bites hardest on levers that change *when* we
  sell, so treat those magnitudes as upper bounds. Most of this competition's
  lineage replays fixed tapes, which softens it but does not remove it.
* **The sample is what the league paired us with**, not a uniform draw, and the
  live half is deliberately enriched for losses and narrow wins.
