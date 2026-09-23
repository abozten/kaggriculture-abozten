# Submission 10 — the two-coins chassis with submission 9's market overlay

## Provenance (read this first)

The chassis is **not ours**. `chassis_core.py` is Dmitrii Gluzdov's public
`router.py` from *Kaggriculture: Two Coins, One Sheep* (LB 2700), vendored
byte-for-byte from that notebook's `%%writefile router.py` cell, together with
its `actions.json`, `LICENSE.txt` and `NOTICE.txt` restored from the notebook's
own hash-checked embedded assets.

It is **Apache-2.0**, and `NOTICE.txt` carries an attribution chain that must be
preserved: prvsiyan (*The Moon Counts Melons*, public v37), yhay81 (the original
13 shop-router action tapes), aurax7 (sale timing and shed projection), and
Dmitrii Gluzdov's own Seven-Turn Rescue. The full licence is retained in
`LICENSE.txt`. Apache-2.0 permits this reuse provided attribution and the licence
are kept — confirm before submitting that it also satisfies the competition's own
rules on reusing public notebooks.

Our contribution is `main.py` and the two overlay modules.

| file | origin |
| --- | --- |
| `chassis_core.py` | Gluzdov's public two-coins `router.py`, unmodified, Apache-2.0 |
| `actions.json`, `LICENSE.txt`, `NOTICE.txt` | that notebook's embedded assets, hash-verified |
| `market_overlay.py` | ours, unchanged from submission 9 |
| `market_predictor.py` | ours, new — and it ships switched off (see below) |
| `main.py` | ours — a thin wrapper that hooks the overlay onto the chassis |

`python extract_public.py` reproduces the vendored files from the notebook and
checks them against the notebook's own integrity hashes.

## Why the chassis changed from submission 9's

Submission 9 was built on ahmetberat's v31 chassis. Three new public notebooks
from the same lineage all beat it outright (12 seeds, both seats):

| matchup | result |
| --- | --- |
| v31 vs frontier | 0/12, mean −$4,175 |
| v31 vs econ | 1/12, mean −$3,344 |
| v31 vs twocoins | 0/12, mean −$3,898 |

Submission 9 still beat all three, because the overlay is worth more than the
chassis gap — but it was carrying the weakest chassis in the field. Two-coins is
the strongest of them, so the overlay was moved onto it.

## Result

Scored against the **field** — v31, econ, frontier and two-coins, each seed in
both seats — because that is what the leaderboard is. A duel against one
reference is not a sample; see "How this nearly went wrong" below.

| | tuning seeds (12) | held-out seeds (16) | all 28 |
| --- | --- | --- | --- |
| submission_9 | 40/48, $+1,087 | 42/64, $+498 | 82/112, $+750 |
| **submission_10** | **40/48, $+1,713** | **49/64, $+909** | **89/112, $+1,254** |

Mean own cash on the held-out seeds: $108,318 against submission 9's $106,373.
The held-out 16 were never used by any tuning decision in this repo.

**Head to head with submission 9 the margin is much narrower**: 18/28 seeds,
mean $+70, median $+227, p=0.09 — an edge, but not a significant one. This is
not a contradiction, it is the shared market. Both agents front-run, so when
they meet they crash the same prices on each other and the advantage collapses.
The leaderboard is not a duel with submission 9; it is a draw against a varied
field, and against the field the improvement is clear. Trusting the head-to-head
number here would be the same mistake as tuning against a single reference.

The remaining weakness is `frontier`, the one opponent both agents lose money
against (submission 10: −$213/seed held out, submission 9: −$804). Frontier is
`econ` plus a conditional six-sheep land investment that fires on a narrow gate;
when it fires it is strong. That is a production-side edge, and this submission
has no answer to it.

## The market predictor, and why it ships at weight zero

The market here is not stochastic: price is a deterministic function of market
inventory, and inventory only moves through our sales, town consumption
(deterministic from the public shop list), buy-backs, and the opponent's sales.
So "predict the market" reduces exactly to "predict the opponent's supply".

`market_predictor.py` estimates it from public state only, three ways: the tape
the chassis is replaying (submission 9's signal); a *pipeline* built from the
opponent's visible tiles, where a fall in their standing produce is a harvest
whose units are now in their shed and heading to market; and a *flow* residual
that backs their realised sales out of the observed inventory change. The
mechanism works — the pipeline fills on a harvest and drains as their sales are
observed.

It still lost. Against the field, 48 games per cell:

| | tape-only | tape + pipeline |
| --- | --- | --- |
| v31 chassis | 40/48, $+1,087 | 29/48, $+94 |
| two-coins chassis | **40/48, $+1,713** | 32/48, $+537 |

About $1,000 a seed on either chassis. The cause is a design mismatch rather
than a bad estimate: `market_overlay`'s front-run rule is a **cliff**, not a
slope — any non-zero pressure drops the price we will accept to 5% of base. The
pipeline estimate is almost always non-zero, because the opponent is nearly
always holding something they have harvested, so a better prediction just
front-runs on every step and hands stock over at the floor. Being right about
what they hold is not the same as being right about when pre-empting is worth it.

The module ships with `WEIGHTS = {"tape": 1, "field": 0, "flow": 0}`, which makes
it exactly submission 9's tape signal — verified: with those weights on the v31
chassis it reproduces submission 9's score to the dollar on every seed tried.
It is kept, switched off, because the negative result is worth keeping and
because the obvious salvage is a one-line change on the *overlay* side: make the
front-run discount scale with predicted pressure instead of switching on at any
amount. `sweep.py` still has the arms wired for it.

## How this nearly went wrong

The first blend sweep tuned against submission 9 alone, over 12 seeds, and put
tape+pipeline **ahead** by $261/seed. Measured against the field the same
configuration was $1,000/seed *behind*. Tuning against a single opponent
selected for a signal that happened to work against that one agent.

The same error briefly reversed the chassis conclusion: with the pipeline signal
switched on, two-coins looked *worse* than v31 (32/48 vs 40/48), and the chassis
swap looked like a mistake. Only the full 2×2 of chassis × signal separated the
two effects. `sweep.py` now scores every arm against the field.

## Hardening

Inherited from submission 9 and re-verified here:

- **Self-calibration.** `marketParams` is a configuration override, so the
  pricing curve is not guaranteed. Once per game the overlay reproduces every
  visible quote from visible supply and stands down for the rest of the episode
  on any disagreement. Verified (`python eval_sub10.py harden`): with
  `{"WOOL": {"base": 400}}` it disables itself, harvests 0 units, and the agent
  scores exactly the chassis' $139,872.
- **Fail-safe.** Any exception restores the chassis' own market orders. The
  overlay is an optimisation, never a dependency. Verified by injecting a
  raising `harvest`: the episode finishes at $107,561, identical to the
  untouched chassis.
- **Loader-safe.** The competition runner does not import an agent; it runs
  `exec(compile(src), {})` in an empty namespace and takes the last callable,
  so there is **no `__file__`** — submission 9's first cut failed validation on
  exactly that. `_agent_dir()` tries `__file__`, then `__code__.co_filename`,
  then the cwd, then `sys.path`, and accepts the first directory that actually
  holds the siblings. `python package_sub10.py validate` reproduces the runner's
  load path against the packaged archive, with and without a known path.
- **Path-safe imports.** Siblings load by path under a name derived from that
  path, so several copies of the agent on `sys.path` cannot collide.
- **Per-episode brain reset**, keyed on player and detected step rollback.

New here:

- **First-act cost.** `kaggriculture` overrides `actTimeout` to **1 second**, and
  it applies to every act including the first. This chassis builds its `Policy`
  lazily on first call, and that constructor deep-copies all 13 719-turn tapes:
  measured at **729 ms**, which leaves almost nothing in hand on slower hardware.
  `_warm_chassis()` calls the chassis' own constructor at import instead, which
  is outside the timed region (`build_agent` runs in `Agent.__init__`; the timer
  wraps only `self.agent(*args)`). Max act is now **5.9 ms**, mean 0.44 ms, and
  the archive validates to the same score as before the change.
- **`sale_horizon`.** The chassis publishes this as a setting, not a constant —
  its own `policy.py` assigns `module.SALE_HORIZON` from `settings.json`. Swept
  against the field: 1 → $+1,473, 2 → $+1,713, 3 → $+1,757. Three is inside the
  noise of two, so it ships at the author's tested default of **2**.

## Reproduce

```
python extract_public.py               # vendor the public notebooks, hash-checked
python build_candidate.py              # build overlay-on-chassis candidates
python package_sub10.py                # build the archive
python package_sub10.py validate       # load it as the competition runner does
python eval_sub10.py gauntlet submission_9,c_twocoins 12     # vs the field
KG_SEED_OFFSET=12 python eval_sub10.py gauntlet submission_9,c_twocoins 16   # held out
python sweep.py blend                  # which supply signals earn their place
python sweep.py horizon                # the chassis' own sale_horizon setting
python eval_sub10.py harden            # calibration and fail-safe checks
```

## Packaged archive

`submission.tar.gz` — 7 members, 187,760 bytes. Verified with
`python package_sub10.py validate`: it loads under the runner's `exec`-based
loader with and without a known path, the last callable is `agent`, self-play
from the extracted archive ties exactly at $76,947, and no step reports an error
status.
