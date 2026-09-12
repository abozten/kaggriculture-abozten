# Submission 19 — a testbed, not a submission

Every lever in this directory is **off**. With all three off it is submission 16
byte-for-byte in behaviour, and it was not uploaded. It exists because the levers
and the harness around them are worth keeping: each one is wired to an
environment variable, so any of them can be re-measured in one command.

The reason none of them shipped is below. Eleven hypotheses were tested against
the league field; none beat submission 16.

## What was actually established

**Submission 16 beats submission 18, decisively and three ways.** Head to head,
28-0-12 over 20 seeds x 2 seats (p=0.0083). On the league field, +1,742 a cell.
And on Kaggle itself: 2384.5 against 2113.6, from submissions made nine seconds
apart, which is the controlled contemporaneous comparison the two were created
for. That also retires submission 10's 2777.6 — a frozen score from a weaker
era, not a better agent.

The mechanism is the chassis. Under an identical overlay, on 71 league cells:

| chassis | win% | mean $ | outcome flips vs sub16 |
|---|---|---|---|
| fused (sub 16) | 52% | +1,018 | — |
| frontier | 49% | +946 | 0 up, 2 down |
| econ | 45% | +273 | 0 up, 5 down |
| **twocoins (sub 18)** | **37%** | **−523** | **0 up, 11 down** |
| v31 | 28% | −14,428 | 2 up, 19 down |

**Submission 16 could not be beaten.** Eleven attempts, all refuted:

| lever | result on the league field |
|---|---|
| idle `WATER` / `CARE` salvage | route already saturates it (6-27 openings a game) |
| route re-selection (constant plan) | −20,851, 15% win rate |
| route fallback for unnamed shop pairs | native optimal on 32/40 cells, no rule to learn |
| shed-overflow relief | +16 mean, p=0.279 |
| `harvest_frac` 0.25 / 0.15 | +3/−1 flips, p=0.31 |
| terminal ramp opened earlier (660/620/580) | p=0.999 **against**, monotone |
| terminal `close_frac` 0.15 / 0.30 | inert |
| terminal off / later, `glut_only` off, `rival` off | all worse |
| `frontrun` off | −10 net flips (p=0.9995) — confirms the shipped setting |
| order-slot priority | 2 up, 4 down |
| `SALE_HORIZON` 1 / 3, `IDLE` off | inert |

The knob results are worth reading as a set: every direction away from the
shipped configuration is neutral or worse. The overlay is at a local optimum.

## The one confirmed defect, still unfixed

Submission 16 surrenders a mean of **$3,734** between its peak money gap and the
final whistle, and in **13 of 31** live cells the peak was a lead that became a
loss. Worst observed: +20,131 at day 17 to −11,049 at the end, against an
opponent rated 2050.

Both obvious responses are measured wrong. Selling earlier is worse, monotonically
and significantly. Refusing to sell cheap is inert. The day-by-day curve says the
opponent simply out-earns us over the last ten days, which points upstream of the
market layer, at production capacity the route commits to mid-game — and the
route is a fixed tape this wrapper never edits.

## Levers, and how to re-measure them

| setting | variable | measured |
|---|---|---|
| `SHED_RELIEF` | `KG_RELIEF=1` | +16 a cell, p=0.279 |
| `SLOT_PRIORITY` | `KG_SLOTS=1` | 2 up, 4 down |
| `ROUTE["fallback"]` | `KG_ROUTE_FALLBACK=<n>` | not separable on this field |

`SHED_RELIEF` is the only one whose premise held up. `shedCapacity` is 100 and the
end-of-day drop discards the overflow, which costs a real but small $123 a game
(mid-day `DROP` overflow and stock left at the buzzer both measured exactly zero).
Recovering $123 is not worth a submission slot: a flat +$1,000 a cell would flip
only 9 of 71 losses.

`SLOT_PRIORITY` rests on a correct reading of the engine — `_process_market`
walks order index *i* for both players together, so our slot 0 competes with
their slot 0 and a late slot eats the depressed end of the curve — but the
chassis already sorts its liquidation sensibly, and reordering mid-game sells
measured negative.

## Instrument

The field is 71 cells: the original 40, plus 31 harvested from the episodes
submissions 16 and 18 actually lost or narrowly won on 2026-09-12. Every one of
the 31 reproduces its real episode **exactly** on both sides (`gt_live.py`:
31/31, mean absolute error 0).

Two lessons about measurement, both paid for in this session:

* **Mirrors lie about anything that changes the route or the timing of a sale.**
  The mirror sweep against submission 18 valued route plan 12 at +$27,710 on one
  board; the league field scores it −20,851 overall. Two near-identical agents on
  the same route tie at a few dollars, so any divergence reads as pure risk.
* **Mean margin is not the objective.** Kaggle rates episode *outcomes*. A lever
  that adds $20k to games already won and loses three by $200 gains on the mean
  and loses on the ladder. Results above are scored on McNemar's over flipped
  outcomes; `outcomes.py` re-reads any saved sweep that way.

40 cells could not resolve a $65-a-game effect (p=0.50). 71 can (p=0.999 on the
terminal sweep). If the next attempt needs more power, harvest more losses.
