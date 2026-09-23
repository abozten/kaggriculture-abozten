# Submission 9 — public v31 chassis with a price-aware market overlay

## Provenance (read this first)

The chassis is **not ours**. `v31_core.py` is Ahmed Berat Ozer's public
Kaggriculture v31 agent (`ahmetberat.ipynb`, EXP-157), vendored byte-for-byte
from that notebook's `%%writefile main.py` cell. It verifies against the
notebook's own integrity assert, sha256
`3a72da1f2b3b31386366988408503f01581c285529137317c785ea4863b341ab`.

It is **Apache-2.0**, and its own header carries a further attribution chain
that must be preserved: prvsiyan (V221B / V224C production and timing lineage),
yhay81 (shop-router-0909 action tapes), Dmitrii Gluzdov (terminal rescue),
aurax7, tetsutani, thomastschinkel. The full licence text is retained inside
`v31_core.py`. Apache-2.0 permits this reuse provided attribution and the
licence are kept — confirm before submitting that it also satisfies the
competition's own rules on reusing public notebooks.

Our contribution is `market_overlay.py` and the wrapper in `main.py`.

| file | origin |
| --- | --- |
| `v31_core.py` | Ahmed Berat Ozer's public v31 agent, unmodified, Apache-2.0 |
| `market_overlay.py` | ours (carried over from submission 8) |
| `main.py` | ours — a thin wrapper that hooks the overlay onto the chassis |

## Why the chassis was changed from submission 8's

Submission 8 was built on the `market-smart-farming` notebook (MSF). Measured
over 28 seeds, both seats, that chassis is simply weaker:

| matchup | result |
| --- | --- |
| MSF base vs ahmetberat v31 | **0/28**, mean −$4,183 |
| submission_8 vs ahmetberat v31 | 17/28 by seed count, but mean **−$1,978** |

Our overlay was already doing real work — it lifts the MSF chassis from 0/28 to
17/28 — but it cannot cover a structural deficit. One seed (6400) cost the MSF
chassis $48,868 on its own. Moving the same overlay onto the stronger chassis
removes that failure and turns the deficit into a lead.

## What the overlay does, and why it has room to work

The v31 chassis already documents a `front_run` layer. It is **dead code in the
shipped build**: the factory call is

```python
_IMPL = make_agent(_ROUTES, router=_router, **_SETTINGS)
```

with no `opponent_plan`, so the layer's guard
`if cfg["front_run"] and self.opponent_plan:` is never true. The overlay fills
that slot from the other side — instead of needing the opponent's tape handed
to it, it reads our own route (both farms route off the same public shop draw,
and all routes converge at step 648) — and it prices the result, which the
chassis layer never did:

1. **Harvest** — sell surplus into a live price rather than on the tape's clock,
   but only above 40% of the item's base price.
2. **Front-run** — for an item the readable schedule is about to flood within 4
   steps, the price we will accept drops to 5% of base.
3. **Glut gate** — do nothing while supply is still below `I0`; if the item is
   scarce and nothing is inbound, the chassis' own schedule will do as well.

Where the chassis' own layer is narrow — 1 step ahead, 4 items, and capped by
its own already-planned sales — the overlay is price-driven and unbounded by the
tape's intent. Steps 701+ are left alone for the terminal machinery.

The chassis is never modified. The overlay only *appends* SELL orders, into
slots the chassis left free, for stock the chassis already decided to hold.

## Result

Packaged archive vs the unmodified v31 chassis, 28 seeds, both seats:

```
seeds won        : 22/28  (79%)
paired mean delta: $+1,311
paired median    : $+1,440
best / worst     : $+4,152 / $-2,491
one-sided binomial p = 0.0019
```

Against the rest of the field (12 seeds, both seats):

| matchup | seeds won | paired mean |
| --- | --- | --- |
| vs submission_8 | 12/12 | $+2,091 |
| vs MSF base | 11/12 | $+3,707 |
| vs starter | 12/12 | $+161,037 |

Each seed is played in both seats and the two averaged; the seats usually
produce identical episodes but not always, so neither is trusted alone.

The edge over the chassis is real but modest, ~1.2%. It is a market-timing edge
only; a larger gain would need a different production plan.

## Two levers that were tried and rejected

Measured on the submission 8 chassis, both lost, and both are deliberately
absent from the code:

- **Holding stock back off the $1 floor** (−$2,437/seed). Restraint props the
  price up and a fixed-clock opponent harvests it. Selling at $1 is never worse
  than not selling: the engine pays the $1 and, at the floor, does *not* add the
  unit to supply.
- **Re-ranking the market order slots** (−$5,166/seed). Routes buy stock into
  the shed and sell it later in the same turn, so hoisting a sell above its
  `BUY_PRODUCT` sells goods the farm does not yet hold. Notably the v31 chassis
  gets this right independently: its `_v224_sales_first` stops promoting a SELL
  when it meets a `BUY_PRODUCT`/`BUY_ANIMAL` of the same item.

## Hardening

- **Self-calibration.** `marketParams` is a configuration override, so the
  pricing curve is not guaranteed. Once per game the overlay reproduces every
  visible quote from visible supply and stands down for the rest of the episode
  on any disagreement. Verified: with `{"WOOL": {"base": 400}}` it disables
  itself, harvests 0 units, and the agent scores exactly the chassis' $140,595.
- **Fail-safe.** Any exception restores the chassis' own market orders.
  Verified by injecting a raising `harvest`: the episode finishes at $108,330,
  byte-identical to the untouched chassis.
- **Loader-safe.** The competition runner does not import an agent; it runs
  `exec(compile(src), {})` in an empty namespace and takes the last callable.
  That namespace has **no `__file__`**, so a module-level `Path(__file__)` fails
  the submission before a step is played. (The first cut of this agent did
  exactly that and failed validation.) `_agent_dir()` therefore tries `__file__`,
  then `__code__.co_filename`, then the cwd, then `sys.path`, and accepts the
  first directory that actually contains the sibling modules. `python
  eval_sub9.py validate` reproduces the runner's load path against the packaged
  archive so the regression cannot recur silently.
- **Path-safe imports.** Siblings load by path under a name derived from that
  path, so several copies of the agent on `sys.path` cannot collide.
- **Per-episode brain reset**, keyed on player and detected step rollback, so a
  reused process cannot carry calibration state between games.
- The overlay is an optimisation, never a dependency.

## Reproduce

```
python eval_sub9.py validate   # load the packaged archive as the runner does
python eval_sub9.py            # 28-seed paired comparison vs the v31 chassis
python eval_sub9.py harden     # calibration and fail-safe checks
python eval_sub9.py field      # vs submission_8, MSF base and starter
```

## Packaged archive

`submission.tar.gz` — 3 members (`main.py`, `market_overlay.py`, `v31_core.py`),
138,267 bytes, sha256
`778962720f4ab2ee49c7c9e8b39786081729aae9b9bdc2e8fcd5db9558dc3508`.
Verified with `python eval_sub9.py validate`: it loads under the runner's own
`exec`-based loader with and without a known path, the last callable is `agent`,
self-play from the extracted archive ties exactly, and no step reports an error
status. Per-act cost is ~6.6 ms against the environment's 1 s `actTimeout`.
