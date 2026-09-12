# Submission 18 — submission 10's chassis, submission 13's overlay

No new code. This is a revert of two regressions that the leaderboard identifies
by controlled comparison, recombining the best-scoring parts already shipped.

## The two regressions

Every submission from 9 to 14 is in the leaderboard with a known score, and two
consecutive pairs differ in exactly one component each. Those are controlled
experiments run against thousands of real opponents, which is a far better
instrument than anything in this repo's local harness.

| sub | chassis | main | overlay | score |
| --- | --- | --- | --- | ---: |
| 9 | v31 | 4c7d4d4e63cc | 475368a76fe0 | 2700.5 |
| **10** | **twocoins** | c3d9661bfe05 | 475368a76fe0 | **2777.6** |
| 11 | frontier | c3d9661bfe05 | 475368a76fe0 | 2723.1 |
| 12 | fused | c3d9661bfe05 | 475368a76fe0 | 2666.3 |
| 13 | fused | 51d4c311c265 | 1c982a2b031d | 2707.0 |
| 14 | fused | 6df835cd8512 | f54411341ace | 2614.2 |

* **Submissions 10 and 12 ship byte-identical `main.py`, `market_overlay.py` and
  `market_predictor.py`.** The only difference is the chassis, twocoins against
  the fused one introduced at 12. **-111.3 Elo.**
* **Submissions 13 and 14 ship the same fused chassis.** The difference is the
  `RIVAL` gap-conditioning layer added at 14. **-92.8 Elo.**
* 12 to 13, same chassis, revised overlay: **+40.7**.

All four scores are converged, not still climbing: over their last 30 episodes
sub 10 wins 43% against mean opposition of 2770 (drift -0.92/game) and sub 14
wins 53% against 2613 (drift +0.38/game).

So this takes submission 10's chassis and submission 13's overlay, which is the
best combination the leaderboard supports and which has never been run:
2777.6 + 40.7 puts the estimate near **2818**.

`RIVAL` is absent here, by construction -- submission 13 predates it.

## Corroboration

`RIVAL` costing 93 Elo is not just a leaderboard inference. Measured separately
against the public field, every gap-conditioned lever built on top of it lost
money too: `TAPER` (decaying the tilt as the season ends) -$182 a game, and
`DEPRESSED` -$1,328. The whole family reads the money gap and asks a higher
price while ahead, and it does not pay.

See `submissions/submission_16/README.md` for the full record of the overlay
levers that were tried and measured, all of which landed at or below +$8 a game.

## What this does not fix

The target was ~2900. If the estimate holds this lands near 2818, roughly 80
short. From submission 10's actual margin distribution -- 98 mature games, win
rate 55.1%, median +$310, p25 -$1,439 -- closing the rest needs about **+$966 a
game**, and nothing in the overlay produced that: the largest validated lever in
this session was +$8.

## The local harness says the opposite, and that is the point

This was scored properly, overlay held constant, against the public field
(4 opponents x 6 seeds x 2 seats):

| chassis | mean margin | vs fused | win rate |
| --- | ---: | ---: | ---: |
| fused | 4,243 | — | 100% |
| frontier | 3,723 | -520 | 100% |
| twocoins | 2,598 | -1,645 | 96% |
| twocoins + sub 10's overlay (= submission 10) | 1,541 | -2,702 | 88% |
| econ | 2,268 | -1,975 | 96% |
| v31 | 1,884 | -2,359 | 96% |

Locally the fused chassis wins by a mile and **submission 10 is the worst agent
on the board** -- the same submission 10 that is the best score this team has
ever posted, at 2777.6.

Both instruments cannot be right, and the disagreement has an obvious cause:
the fused chassis was built at submission 12 and tuned against these four public
agents. Scoring it against its own tuning set is not a measurement. The tell is
the shape of the result -- submission 14 beats this entire field **100%** of the
time by +$4,147 a game, while winning 53% in the league against 2613-rated
opposition. A field you never lose to cannot rank you.

The leaderboard comparison has none of that: 212 real episodes, thousands of
distinct opponents, one component changed, both scores converged. Where the two
disagree this repo should believe the league, and this submission does.

It is a judgement call and it should be labelled as one. If submission 18 comes
back below 2707 the call was wrong, and the fused chassis really is stronger
against the real distribution.

## The terminal window is too small to be worth optimising

The `TERMINAL` ramp -- a linearly falling price cutoff over steps 701-717 -- is
the obvious thing to improve, since the quantity there is forced and both inputs
are exactly known (the price curve is reproduced quote-for-quote by
`check_calibration`, and the town's drain is a fixed 4-step schedule). Replacing
the heuristic with an even split across the remaining turns is derivable rather
than fitted, so it would not need the local field to justify it.

It is not worth building. Instrumenting `harvest` to count only the units the
layer sells inside that window: **15 units across 3 games on the fused chassis,
28 on twocoins** -- about nine a game, and zero on some seeds. The chassis has
already liquidated the shed through its own `SELL <item> 1000` sentinels by the
time the window opens, so `spare` is rarely positive and the branch mostly no-ops.
Perfectly rescheduling nine units cannot be worth $966 a game.

This also corrects an attribution: the +40.7 Elo from submission 12 to 13 can
**not** be credited to the `TERMINAL` ramp, which is what 13 visibly added to the
overlay. A layer moving nine units a game does not move 40 Elo. It must come
from the other half of that change, `main.py` c3d9661bfe05 -> 51d4c311c265, which
is not isolated by any pair on the leaderboard and so remains unattributed.

## There is no local instrument that can settle this

The obvious fix is a stronger field, and the obvious candidates are our own
submissions: they carry known league scores (2777.6 / 2707.0 / 2614.2) and sit
~150 Elo above the public agents. It does not work.

* On seed 700, submission 10 against submissions 13 and 14 both end **exactly
  level** -- delta $0. The whole lineage replays near-identical tapes on a board
  that never changes, so intra-lineage games degenerate. The league shows the
  same thing: submission 14's validation episode against itself tied at
  $65,652 apiece.
* Where they do separate, they separate the wrong way. Submission 10 loses to
  both 13 and 14 on seeds 900, 2222 and 5400 -- against a leaderboard that puts
  it 71 and 163 Elo ahead of them.
* Submissions 13 and 14 are nearly indistinguishable locally (-248 vs -248,
  -9,596 vs -9,548, -451 vs -451) despite the 93 Elo that `RIVAL` costs. It only
  fires on a money gap, and near-clones do not open one.

So both available fields are unusable: the public agents are too weak and are
the fused chassis's own tuning set, and same-lineage opponents either tie exactly
or rank backwards. Every local number in this repo -- including every lever
measured this session -- inherits that. It is the most likely explanation for how
submissions 12 and 14 came to be shipped at all: they measure well locally.

Until there is a field that ranks the way the league does, the leaderboard is the
only instrument, which means one change per submission and patience.
