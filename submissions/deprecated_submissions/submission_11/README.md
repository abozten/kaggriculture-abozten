# Submission 11 — the frontier chassis with submission 9's market overlay

## Result

Scored against the **field** — v31, econ, frontier and two-coins, each seed in
both seats — because that is what the leaderboard is, not a duel with our own
previous entry.

| | tuning seeds (12) | held-out seeds (16) | all 28 |
| --- | --- | --- | --- |
| submission_9 | 40/48, $+1,087 | 42/64, $+498 | 82/112 (73%), $+750 |
| submission_10 | 40/48, $+1,713 | 49/64, $+909 | 89/112 (79%), $+1,254 |
| **submission_11** | **46/48, $+3,112** | **60/64, $+3,567** | **106/112 (95%), $+3,372** |

The held-out block scores *higher* than the tuning block, so this is not a
tuning artifact. The held-out 16 were never used by any tuning decision in this
repo. Per opponent, held out:

| | vs v31 | vs econ | vs frontier | vs twocoins |
| --- | --- | --- | --- | --- |
| submission_10 | 12/16 $+1,277 | 13/16 $+1,280 | 10/16 $-213 | 14/16 $+1,294 |
| submission_11 | 15/16 $+4,043 | 15/16 $+4,252 | 15/16 $+2,240 | 15/16 $+3,733 |

It beats every opponent individually, including the chassis it is built on.
Submission 10's one losing matchup becomes its best.

## Head to head with submission 10 it is a wash, and that is expected

```
submission_11 vs submission_10   13/28 (46%)   mean $+1,633   median $-90   p=0.71
```

Submission 11 wins **fewer than half** the direct games. The positive mean is
carried by a few large wins (+$9,624 on seed 6200) and the median is -$90: on a
typical seed the two agents finish level.

This is the mechanism showing through, not a contradiction. The two agents run
the same yhay81 tape except on the ~25% of seeds where the wool gate fires. On
the rest they are near-identical agents front-running the same market into each
other, so the difference is noise around zero. The entire gain lives in a tail
that a win-count cannot see and a 28-seed median actively hides.

Submission 10 showed a weaker form of the same thing against submission 9
(18/28, p=0.09). The leaderboard is a draw against a varied field, not a duel
with our own previous entry, which is why the gauntlet above is the number that
decides this. **"Beats submission 10 head to head" is not a claim this
submission can make.**


## What changed, and how it was found

Only the chassis. `main.py`, `market_overlay.py` and `market_predictor.py` are
byte-identical to submission 10; `chassis_core.py` is the frontier notebook
instead of the two-coins one. No new strategy code was written.

Submission 10's open weakness was `frontier`, the one opponent it lost money to
(-$213/seed held out). Running that matchup through the C++ simulator in
`../../fastsim_cpp/` located the cause exactly. Frontier's whole edge is a single
branch, `_v233_eligible` (`kaggle_logs/_frontier/main.py:1174`): on **day 12,
hour <= 1**, buy the SE quadrant and six sheep, gated on

- `YARN_STORE` unlocked **twice**, `WOOL >= 220`, `WHEAT <= 45`
- exactly NW/NE/SW owned, SE still locked, no sheep already held
- the native tape not itself buying land or sheep on days 12-29
- money >= budget + $3,000

`YARN_STORE` is a single-product shop with a 2x demand multiplier, so two of them
drain WOOL at 4x base: inventory stays low, price stays pinned high, and six
sheep feed straight into it. It is a wool corner that exists only when the shop
draw offers it. It fired on **4 of the 16 held-out seeds**.

Splitting submission 10's record on that condition:

| | seeds | record vs frontier | margin/seed |
| --- | --- | --- | --- |
| gate does not fire | 12 | 9W-3L | $+1,102 |
| gate fires | 4 | 1W-3L | $-4,453 |

The entire frontier deficit was that one branch.

## Two measurements that were wrong on the way, and what corrected them

**Grafting frontier's tape onto ours has a ceiling of zero.** Replaying
frontier's actions against frontier on symmetric farms is a mirror match: it
ties by construction. The graft experiment (`fastsim_cpp/graft.cpp`) measures the
size of the gap and can never find an improvement. It is still worth keeping for
what it decomposed — splicing the halves separately showed the investment is
indivisible:

| splice from day 12 | effect |
| --- | --- |
| units only (the farm work, no purchases) | +/-$7 |
| orders only (buy land and sheep, no labour) | **-$20,154** |
| both | the mirror tie |

Capital without labour is money set on fire; labour without capital is a no-op.
That also explains why splicing one step late is catastrophic: miss the single
`BUY_LAND` and every later action in that quadrant is spent on land you do not
own.

**The ablation overstated the play's value by 3x.** Deleting the land and animal
orders from frontier's recorded tape (`fastsim_cpp/ablate.cpp`) cost it $15,426
to $27,297 on the firing seeds. But deleting `BUY_LAND` leaves the labour that
was going to work that quadrant stranded, so most of that is wasted farm-hand
turns rather than foregone wool. The clean counterfactual was already available:
**`econ` is frontier minus exactly this branch** (`_V233_PARENT=agent`,
`_frontier/main.py:1165`). Playing them against each other:

| seed | frontier | econ | marginal value |
| --- | --- | --- | --- |
| 5000 | $128,767 | $120,339 | $+8,428 |
| 5600 | $98,798 | $88,425 | $+10,373 |
| 6200 | $125,384 | $115,615 | $+9,769 |
| 6500 | $128,988 | $127,554 | $+1,434 |

Mean **$+7,501** when it fires — about a third of what the ablation implied.

## Why this was missed until now

The chassis for submission 10 was chosen by ranking the **bare** public
notebooks against each other: two-coins beat frontier head to head, so the
overlay went onto two-coins. `build_candidate.py` had already built `c_frontier`,
but it was never scored against the field — the 2x2 that settled the chassis
question covered v31 and two-coins only.

The bare-chassis ranking does not predict the chassis-plus-overlay ranking,
because the overlay interacts with what the chassis produces. A chassis running
six sheep into a cornered wool market gives a price-aware overlay far more to
work with than one that is not. This is the same error as the blend sweep
described in submission 10's README, one level up: a ranking measured in one
context was carried into another where it did not hold.

## Risks checked

- **Does our overlay break the gate it is inheriting?** The overlay front-runs,
  which depresses prices, and the gate needs `WOOL >= 220` at day 12. Exported
  `c_frontier` traces and counted the day-12 orders directly: the gate fires
  **4/4** on the firing seeds. The overlay and the wool corner coexist.
- **First-act cost.** `kaggriculture` overrides `actTimeout` to 1 second and it
  applies to the first act. Submission 10 needed `_warm_chassis()` because the
  two-coins `Policy` deep-copied 13 tapes on first call (729 ms). Measured here
  under CPU load: **max 2.2 ms per act, mean 0.36 ms** over a full episode. The
  693 ms import is `build_agent` inside `Agent.__init__`, outside the timed
  region.
- **Loader-safe.** `python package_sub11.py validate` loads the archive the way
  the runner does — `exec(compile(src), {})` with no `__file__` — with and
  without a known path. The chassis derives its own directory from
  `agent.__code__.co_filename` and needs no data file beside it.
- **Self-play ties at $76,947, the same figure submission 10 self-plays to.**
  This is expected, not a packaging error: both chassis route off the same
  yhay81 tapes, and on seed 700 the gate does not fire, so they emit the same
  actions. The C++ diff confirms the two tapes are identical for the first ~288
  steps.
- **Self-calibration and fail-safe** are `market_overlay.py` behaviours,
  unchanged from submission 10 and re-verified there.

## Provenance

The chassis is **not ours**. `chassis_core.py` is the public *frontier: the soil
remembers rain* notebook, vendored byte-for-byte and unmodified. It is
**Apache-2.0** and carries the full licence text inline (lines 248-440) together
with its attribution chain: **yhay81** (the original 13 shop-router action tapes,
*Shop Router 0909*), **prvsiyan** (single-file packaging), **aurax7** (sale
timing and shed projection, *Reactive Router*), and the `_v233_*` land-and-sheep
branch added in the frontier notebook itself.

Apache-2.0 permits this reuse provided the attribution and licence are kept, and
they are. Confirm before submitting that it also satisfies the competition's own
rules on reusing public notebooks.

| file | origin |
| --- | --- |
| `chassis_core.py` | the public frontier notebook, unmodified, Apache-2.0 |
| `market_overlay.py` | ours, unchanged from submission 9 |
| `market_predictor.py` | ours, still shipping at weight zero (see submission 10) |
| `main.py` | ours — the same wrapper submission 10 uses, unchanged |

## What this does not claim

- The field is four public notebooks, **three of which lack this play**. A real
  leaderboard where others have also copied it would compress the margin. The
  +$2,240 against frontier itself is the more conservative read.
- Everything about the *mechanism* was measured on recorded tapes against a
  frozen opponent. The final scores above are full Python episodes against live
  reactive agents; the tape work was diagnosis, not selection.

## Reproduce

```
python build_candidate.py                                     # build the candidates
python package_sub11.py                                       # build the archive
python package_sub11.py validate                              # load it as the runner does
python eval_sub10.py gauntlet submission_10,submission_11 12  # vs the field
KG_SEED_OFFSET=12 python eval_sub10.py gauntlet submission_10,submission_11 16   # held out
```

The C++ diagnosis, from `fastsim_cpp/`:

```
python export_trace.py --agents ../submissions/submission_10/main.py,../kaggle_logs/_frontier/main.py 5000 5600 6200 6500
./validate.exe replay_main_5000.txt    # the port must reproduce the episode first
./ablate.exe   replay_main_5000.txt    # what the land-and-sheep orders are worth
./graft.exe    replay_main_5000.txt    # units vs orders vs both
```
