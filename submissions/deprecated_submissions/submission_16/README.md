# Submission 16 — overlay levers, measured

Submission 14 plus four new levers on the market overlay, three of which are
switched off because they were measured and did not work. This file is the
record of what was tried and what it was worth, so the same ground is not
covered twice.

## Where this came from

Submission 14's league record was 49-7-1 when first pulled. Every one of the
seven losses was narrow (-$488 to -$2,294) and every one sat inside the band
where |margin| < $3,000; it was undefeated in all 37 games decided by more.
Two structural facts came out of the replays and shape everything below:

* **The board is identical in every episode.** Same tile fingerprint across all
  19 games sampled. The town's *shop draw* is the game's dominant random
  variable, and it is worth a lot: final money ranged $67k (zero milk shops) to
  $143k (five).
* **The route is a fixed tape.** Across 19 league games it planted exactly 163
  wheat / 31 carrot / 33 strawberry / 12 melon / 0 tomato — stdev 0.00 — and
  placed its eight cows on days [0,0,2,3,6,6,7,7] every single time, whatever
  the town had drawn. The opponents build the identical COW=8 SHEEP=6 GOOSE=3,
  because the field descends from the same public shop-router notebooks.

## What the target actually is

Sub 14 converged at ~2617 over 90 episodes, winning only 57.5% of its last 40
against mean opposition of 2604. Its margin distribution over 58 mature games
is tight — p25 -$546, median +$1,504 — so shifting it moves the win rate fast:

| edge per game | win rate |
| ---: | ---: |
| +$0 | 65.5% |
| +$500 | 74.1% |
| +$1,000 | 82.8% |
| +$2,000 | 87.9% |

~2900 against ~2620 opposition needs roughly 83%, so the bar is about
**+$1,270 per game** — near 1.3% of score.

## The levers

### DEPRESSED — measured negative against the field, off

`harvest_frac` is a share of each product's *base* price, and base is a
constant. Once the pool is deep in glut that stops being a price decision:
MILK quotes $17 against a $160 base in a town that drew no milk shop, so the
0.40 cutoff asks $64 for a unit the market will never pay, the layer appends
nothing, and the line defers to the terminal ramp. RIVAL makes it worse, scaling
that cutoff by up to 3.0 while ahead. Below `level` of base the price is not
coming back, so the same escape `frontrun` already applies to inbound supply
fires on a collapsed market instead.

A paired mirror A/B against submission 14 liked it: low-milk seeds **7/8,
+$290, p=0.035**, exactly the predicted regime. That number is real and it is
also meaningless. Against the public field the same lever scores **-$1,328 a
game**, win rate 100% -> 92%, with 1 of 40 (opponent, seed) cells improving.

**The mirror was the wrong instrument.** In a mirror both agents dump into the
dead market at the same moment and split the same collapsing curve, so the
comparison is nearly symmetric and the change looks free. Against a field that
does *not* dump, selling at 5% of base hands stock over cheaply and depresses
the curve for our own later sales. A mirror A/B flatters any lever that changes
*when* we sell — which is every lever this overlay has. Every result in this
file scored only against submission 14 should be read with that in mind.

### FERTILIZER_SALES — measured inert, off

The premise was that ~84% of collected fertilizer is not an input at all (the
route runs ~380 COLLECT_FERTILIZER against 61 FERTILIZE) and so the layer should
schedule it. Wrong: the chassis already issues a `SELL FERTILIZER 1000` sentinel
nearly every turn, so `already` swamps any reserve and `spare` is never
positive. **0/12 seeds changed, mean $0, worst $0** — not a wash, literally no
effect on any game.

### TAPER — measured negative, off

Patience while ahead is an option on a later price, and it expires; the tilt as
written reads the same gap at step 690 as at step 300. The motivating number is
real — in five of seven losses we led at step 648 and were behind by 719, mean
swing -$1,189, against -$135 in the twelve close wins.

It still does not pay. Against the public field: **-$182 per game**. Note also
that a mirror A/B cannot measure this at all — against a near-clone the money
gap stays near zero, so `tilt` is 1.0 and tapering it is a no-op (exactly 0 on
12/12 seeds). Anything gap-dependent has to be scored against the field.

### IDLE — kept, on; the only lever that is not negative

The tape runs out of things to say: 427 PASS worker-turns a game, ~20% of all
turns three workers have, and 135 of them standing on a tile with something
collectable. Only the **animal** cases are taken — animal fertilizer regenerates
daily and animal product is capped at `max_held`, so both are use-it-or-lose-it
and collecting them forfeits nothing. A standing *plant* is the opposite: all
90.8 plant-idle turns are one-time crops below cap, where HARVEST ends the plant
and destroys the yield it had not grown yet. Those are deliberately left alone.

Gross value at event-time prices looked like $1,155/game. Realised against the
field: **+$8**. The gap is price endogeneity — collecting more fertilizer means
selling more fertilizer, and the curve moves $0.20 a unit. The same trap sank
the submission 15 dairy gate.

## Scoreboard, all against the public field

4 opponents x 10 seeds x 2 seats, paired by (opponent, seed), vs submission 14:

| variant | mean margin | vs sub 14 | win rate |
| --- | ---: | ---: | ---: |
| submission 14 | 4,147 | — | 100% |
| idle only | 4,156 | **+8** | 100% |
| depressed only | 2,819 | -1,328 | 92% |
| idle + depressed | 2,829 | -1,318 | 92% |
| taper only | 3,965 | -182 | 100% |
| idle + depressed + taper | 2,693 | -1,454 | 92% |

Submission 16 therefore ships as submission 14 plus `IDLE` and nothing else:
**+$8 a game**, against a +$1,270 target. It is not worth a submission slot on
its own.

## Why the overlay is near its ceiling

Season totals across 15 games, both players combined, against what the town
actually consumes:

| good | town demand | units sold | ratio |
| --- | ---: | ---: | ---: |
| TOMATO | 161 | 5 | 0.03x |
| CARROT | 348 | 170 | 0.49x |
| EGG | 256 | 140 | 0.55x |
| WHEAT | 470 | 308 | 0.65x |
| STRAWBERRY | 445 | 429 | 0.96x |
| MILK | 311 | 340 | 1.09x |
| WOOL | 212 | 253 | 1.19x |
| MELON | 30 | 144 | 4.80x |

This looks like a mis-planted crop mix, and it is not — revenue per tile-day
settles it, because the base prices differ by 10x:

| crop | yield/tile/day | mean price | revenue/tile/day |
| --- | ---: | ---: | ---: |
| MELON | 0.55 | 105.1 | **57.8** |
| CARROT | 0.75 | 49.0 | 36.7 |
| STRAWBERRY | 0.24 | 140.9 | 33.8 |
| WHEAT | 0.80 | 40.6 | 32.5 |
| TOMATO | 0.33 | 70.3 | 23.2 |

Melon earns the most per tile-day *even at 4.8x oversupply*, and tomato earns
the least — which is exactly why its 161 units of demand go unserved by both
players. The crop mix is defensible and the ratios alone do not condemn it.

The overlay only decides *when* stock leaves the shed. Every lever that tries to
move more units through a market whose prices are endogenous returns ~$0,
because the extra supply pays for itself in a lower curve.

## The existing tuning is already at a local optimum

`harvest_frac`, `glut_only` and the terminal ramp were tuned long ago against
the *unmodified chassis*, and `RIVAL["scale"]` was never swept at all -- it was
set to 2000 and every league loss sits inside that band, where tanh is steepest.
All four re-scored against the public field, 4 opponents x 10 seeds x 2 seats:

| knob | vs submission 14 |
| --- | ---: |
| `glut_only` off | -783 |
| `harvest_frac` 0.30 (from 0.40) | -170 |
| terminal ramp from step 680 (from 701) | -224 |
| `RIVAL["scale"]` 8000 (from 2000) | -230 |

`glut_only` is the notable one. It makes the layer skip any item priced *above*
base -- which reads backwards, since those are the scarce, expensive goods -- so
it looked like a bug. It is not: turning it off costs $783 a game. The route's
own schedule really does get as good a price for those units, exactly as the
original comment claims.

## The headroom that looked real and was not

The fourth quadrant is never bought: the tape ends holding 3.07 of 4 (1 game in
15 buys the last), leaving 25 tiles LOCKED all season while it sits on $30,013
at step 400 against a $4,000 price. That looks like five figures of tile-days
left on the floor, and an expansion layer was built to take it — buy SE, hire
extra hands, farm it with TOMATO (the one crop the tape never plants, so no
atomic-PLANT collision, and 0.03x supplied so the units would clear near base).

It fails, and the reason is the interesting part.

**The route already hires 11 hands, not 2.** The expansion assumed it ran three
workers and drove hand indices 2 and up; those were the route's own workers, and
taking them over collapsed seed 700 from $81,645 to $26,668. An earlier version
also sized its hire target off `len(action["hands"])`, which the chassis grows to
match the hands it can see — a feedback loop that reached 22 hands in one day and
took a $33,269 farm to $157.

**Labour is priced out at exactly where the route stops.** `_hire_cost` is
fib(hires_today):

| hires that day | marginal | season cost (x30) |
| ---: | ---: | ---: |
| 11 (what the route does) | $89 | $6,960 |
| 12 | $144 | $11,280 |
| 15 | $610 | $47,880 |
| 17 | $1,597 | $125,400 |

Six extra hands cost **$118,440 a season** against a ~$100k score. The 12th
worker is not worth $144 a day, so the route stops at 11 — and the fourth
quadrant goes unbought because there is no affordable labour to farm it, not
because the tape forgot it. It is correctly not bought.

This also corrects the PASS figure quoted above: 427 idle turns is ~5% of the
8,640 worker-turns twelve workers have in a season, not 20%. The farm runs at
about 95% utilisation.

## What is left

* **Tile-days and worker-turns are the binding constraint, not demand.** Overall
  sold/demand is 0.80x: the town would buy more than both farms together
  supply. By step 700 the farm has wound down to 21.7 planted tiles with 36.8
  sitting empty.

## Conclusion

Submission 14 is at a local optimum on every axis examined here:

* **Sale timing** — every overlay lever measured at or below zero, because
  prices are endogenous and extra volume pays for itself in a lower curve.
* **Crop mix** — melon returns the most per tile-day even at 4.8x oversupply;
  tomato returns the least, which is why its demand goes unserved.
* **Labour** — 11 hands sits right at the fib pricing frontier; the 12th costs
  $144/day and is not worth it.
* **Land** — the fourth quadrant is correctly unbought, because staffing it
  costs more than the season is worth.

Submission 16 ships as submission 14 plus `IDLE`: **+$8 a game** against a
+$1,270 target. That is not a path to 2900, and no rearrangement of this layer
is. Reaching 2900 needs a different chassis — one whose route reads the town's
shop draw before committing, which is the one thing every agent in this lineage
has in common and none of them do.

## Harness notes

Three harness bugs were found here, two of which had produced fake results.
Anything measured before them is void:

* `ProcessPoolExecutor` reuses workers, and `market_overlay` reads its env
  overrides once at import — so every game after the first in a worker silently
  used the first config. This is what made a three-level sweep return three
  byte-identical rows. Fixed with `max_tasks_per_child=1`, plus a per-game probe
  that reports the config actually applied and a `nothing` control that must
  return exactly $0.
* A verification loop reused the variable `f`, clobbering the farms list.
* Valuing salvaged goods used the price from the last loop iteration (end of
  game, when fertilizer has crashed to $1) rather than the price at each event.

Sweeps tune on the first 12 seeds and validate on the remaining 16; gap-
dependent levers are scored against the public field, never a mirror.
