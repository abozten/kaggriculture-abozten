# Sub 62 study: clone-loss anatomy of sub 58

Status: **research only, nothing built.** Question: sub 58 loses 38 of 120 official games against clones of our tape. What decides those games, and is any of it a market-layer lever?

Data: all 137 official sub 58 episodes (`submission_58/runs/official_replays` + `submission_60/runs/official58`), plus episode 113769898 (RS Turley, `runs/eps`). "Clone" means the farm tile distance stays ≤1 through day 5 (sub 60's gate).

## Tools

| tool | what it does |
|---|---|
| `tools/clone_anatomy.py` | per-turn exact market fills for both seats (engine lockstep, as in `submission_51/tools/anatomy.market_cash`), daily farm tile distance, per-seat money/hires/animals/plantings → `runs/anat.jsonl` |
| `tools/clone_report.py` | margin by category, volume vs price per item, divergence day, cash gap by day and phase, top categories per loss |
| `tools/timing.py` | fill price / that day's max quote, hour-0 share, lot size per seat → `runs/timing.jsonl` |
| `tools/race.py` | same-day sale races: who sells a big lot first and what the day is worth |
| `tools/endstock.py` | stock and tile yield left at the final step |

## Findings

**The losses are close and late.**
- Clone record: 82-38. Median loss −$1.5k, and 14 of the 38 losses are within $1k. Seat makes no difference (39/60 vs 43/60).
- Cash margin is even through day 17: losses are +$9 at day 18. It then falls to −$2.0k by day 27. By phase (days 18–23 / 24–29): losses −$1.5k / −$1.4k, wins +$0.4k / +$1.1k.

**Divergence predicts the loss.** Divergence day is the first day the farm tile distance exceeds 3.

| Clone group | Games | Win rate | Median margin |
|---|---|---|---|
| never diverges (pure mirror) | 61 | 79% | +$881 |
| diverges d6–7 (rival's day-6 route differs from our ridge4 pick) | 20 | 60% | +$1,004 |
| diverges d10–17 (rival switches tape mid-season: more tomato and strawberry) | 11 | **36%** | −$1,833 |
| diverges d18+ | 28 | 64% | +$789 |

**Not leaks (measured and ruled out).**
- *Fill efficiency within the day* (fill / that day's max quote): us and the rival are equal to within ±$130/game on every item in clone games.
- *Season-end liquidation*: days 27–29 prices match, and we finish with $0 held and $50 of fertilizer on tiles.
- *"Residual" cash* (−$700/game, looks like a leak): a measurement artifact. Big wheat-pump SELLs were modelled as filling freshly harvested wheat still in a hand's inventory. It belongs to wheat, so our real mirror wheat edge is about +$400/game, not +$1.1k.
- *Wheat losses to non-pumpers* (Evil Mango, Planned Economy, Giulio: rival buys about 200 wheat, we buy about 6,000): the rival grows and sells more of its own wheat after its farm diverges. This is production, not market; it includes a 150–210 unit day-29 dump.

**The one market lever: the evening wool race.**
- On shearing days both farms hold the same 24–42 wool. Some clones sell their big lots at h17–18. Our tape sells at h20–21, after their lots have crashed the book (for example against Madiyar on day 27: us 33 @ $48, them 33 @ $122; day 21: us 36 @ $80, them 36 @ $149).
- Across the 120 clone games, the rival goes first in the evening wool wave 52 times to our 27. Those days cost −$370/game (net about −$290/game). Against the 10 clones that consistently lead us on wool, we win 40% (baseline 68%).
- Milk and strawberry evening races are even or favour us.
- In the code, v9 RACE (`dist/main.py:3751`) only deepens the reservation horizon, and `sell_lead` pulls a planned lot at most one step early. Nothing moves our lot ahead of a rival that sells 3 hours before our tape.

## RS Turley, episode 113769898 (−$7.0k)

This is a non-clone game: the farm tile distance is 11 on day 0.
- **Strawberry −$8.0k.** The rival held through the day-26 glut (hour-0 quote $85, holding 14→28→34 units) and sold 46 at h21 on day 29 at $190→162. We sold our lots at h0: day 24, 21 @ $151→108; day 26, 18 @ $108→76.
- **Carrot −$3.7k is volume, not waiting.** Our average carrot price was higher ($47.5 vs $44.7). They planted about 41 carrot tiles in a steady flow over days 13–21 for PET_CAFE/FARMERS demand. We plant 28 only on days 25–27, after the strawberries end, and some are pulled at age 2 when the season ends (2.9 units per tile vs their 3.6).
- Across all 18 non-clone games, the rival sells strawberries first in 93 of 130 same-day races. Most of that comes from their earlier and larger strawberry production, not timing alone.

## Next step

A reactive **wool lead**:
- From public inventory flow (the v9 RACE identity), learn the hour at which the rival's evening wool wave starts on shearing days.
- On the next shearing day, pull our planned wool lot to one turn before it, only while the quote is above base.
- Leave the lot alone against rivals that do not lead, so the town-demand recovery is kept.

The prize is bounded at about +$300/game in clone games, plus flips among the wool-led losses. Score it paired against sub 58 in live duels against a clone variant that sells wool at h17, and never on recorded tapes ([[tape-field-substitution-bias]]).
