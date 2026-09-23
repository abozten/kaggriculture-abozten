# Submission 14 — Opponent Conditioning

Submission 13 plus the first thing in this lineage that reads the opponent.

Every `farms[...]` access in the chassis is indexed by our own seat, so until now
the agent has been blind to whether it was winning. `farms` is shared state in
this engine (`kaggriculture.py` hands both agents the same list), so the
opponent's money is public and free to read. Their shed and per-farmer
inventories are **not** public, which is why the gap is measured in money.

## The change

`market_overlay.RIVAL` scales the price the overlay insists on before releasing
stock, interpolated by `tanh` of the money gap:

```
RIVAL = {"on": True, "start": 288, "scale": 2000.0, "lead": 3.0, "trail": 1.0}
```

When comfortably ahead the overlay grows patient and stops handing stock to a
market it no longer needs to beat. When not ahead the multiplier is 1.0 and the
agent is submission 13 exactly.

## Result — vs the public field

Five public agents (`frontier`, `twocoins`, `econ`, `v31`, `v34`), both seats,
on the 16 seeds no tuning decision has ever seen:

| Agent | Held-out (80 games) | Mean / seed | Worst seed |
| :--- | :---: | :---: | :---: |
| Submission 13 | 74 / 80 (92%) | +$3,650 | −$1,024 |
| **Submission 14** | **80 / 80 (100%)** | **+$4,784** | **+$227** |

+$1,134 a seed, no losses in 80 games, and the worst case turns positive.

The held-out number is +$4,784 against +$4,787 on the tuning seeds — a $3 gap.
That is what a one-parameter monotone rule looks like when it is not overfitted.

## The control that matters

We are ahead of this field from roughly step 288, so "mute once ahead" could
have been a timer in disguise. It is not. A plain step cutoff looks excellent on
the tuning seeds and falls apart on unseen ones, which is the opposite of how
the gap rule behaves:

| | Tuning (36 games) | Held-out (80 games) | Worst held-out seed |
| :--- | :---: | :---: | :---: |
| Submission 13 baseline | +$3,420 | +$3,650 | −$1,024 |
| CLOCK: overlay off after step 288 | +$4,102 | — | — |
| CLOCK: overlay off after step 360 | +$4,119 | +$3,619 | **−$6,277** |
| CLOCK: overlay off after step 480 | +$4,108 | — | — |
| **GAP: `lead` 3.0** | **+$4,787** | **+$4,784** | **+$227** |

The three clock rows sit within $17 of each other across a 200-step range, then
one of them loses $6,277 on a held-out seed. The wealth gap is not a proxy for
the clock; the clock was a fragile proxy for the gap.

## What was NOT tuned, and why

**`trail` stays 1.0.** Against a field we beat ~97% of the time the trailing
branch essentially never executes, so any value fitted to it would be noise.
Leaving it inert also means the agent is submission 13 exactly whenever it is
behind — the regime these seeds cannot measure, and the one that decides a game
against a stronger opponent.

**The sign is the opposite of the theory.** A relative-payoff argument says a
leader should crash the curve to deny the trailing player a recovery. Measured,
that loses: `lead` 0.7 (dump when ahead) scores +$3,070 a seed against the
field, below the +$3,420 gap-blind baseline. Growing *patient* while ahead is
what wins. The `lead` curve also turns over — 8.0 scores +$4,725 held-out
against 3.0's +$4,784 — so this is not merely "switch the overlay off when
winning".

## Caveat: the mirror match cannot see this change

Head-to-head, all 28 seeds, both seats:

| Opponent | Record | Mean / seed |
| :--- | :---: | :---: |
| vs Submission 13 | 0W – 27T – 1L | −$23 |
| vs Submission 12 | 23W – 3T – 2L | +$127 (p=0.0005) |
| vs Submission 11 | 22W – 0T – 6L | +$306 (p=0.0019) |

Against submission 13 the two agents tie on 27 of 28 seeds. This is structural,
not a regression: both start with equal money, so in a mirror match the gap
never opens, `tanh(0) = 0`, and the tilt never fires. **The 28-seed head-to-head
convention used by earlier submissions in this repo is blind to this change**,
and so is the self-play smoke test in `package_sub14.py` (which says so when it
runs). The field measurement is the one that carries the evidence — and the
leaderboard plays other people's agents, not our own.

## Rejected: targeting forced sellers

Also built and measured this round, and **shipped switched off**
(`TUNE["aim"] = False`). The idea was to front-run the opponent specifically
when the rules compel them to sell — the public `max_lifespan_step` decay clock,
and a shed-crowding proxy — instead of on a fixed 4-step schedule window.

| | Record | Mean / seed |
| :--- | :---: | :---: |
| vs submission 13, head-to-head (12 seeds) | 10W – 1T – 1L | **+$275** (p=0.019) |
| vs the field | 34 / 36 | **+$3,126** |
| ... where submission 13 itself scores | 35 / 36 | +$3,420 |

It beats the reference agent by $275 a seed and loses to that same agent by $294
a seed once both are measured against the field — the identical reversal already
recorded in `market_predictor.py` for the `field` weight, from the same cause: a
duel against one opponent is not evidence, because the two agents share a market
and a change that merely moves money between them looks like a gain.

Replacing the fixed window with it (`aim_only`, which is what "target forced
sellers instead of a fixed schedule" literally proposes) is far worse: 3W–0T–9L,
−$797 a seed. Whatever the tape window is doing, it carries most of the value.

The measurement code is kept because it is sound — the decay clock is exactly
observable and the signal is correctly rare. It is the *use* of it that does not
pay.

## Packaging & verification

- Archive: `submissions/submission_14/submission.tar.gz` (60,445 bytes, USTAR).
- `chassis_core.py` is byte-identical to submission 12's; only `main.py`,
  `market_overlay.py` and `market_predictor.py` differ from submission 13.
- Loads as `agent` with both `path=` and `path=None`; self-play ties at $76,947
  with no error statuses.
- With `KG_RIVAL=0` the delta against submission 13 is exactly $0 on all 28
  seeds, so the layer is provably inert when off.

## Provenance & License

Unchanged from submission 13 — Apache-2.0 throughout, full attribution chain:
yhay81 (*Shop Router 0909* tapes), prvsiyan (*Frontier* `_v233`), aurax7
(*Reactive Router*), Dmitrii Gluzdov (*Two Coins, One Sheep* `reserve_sales`).
