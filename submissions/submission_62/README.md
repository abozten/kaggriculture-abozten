# Sub 62: clone-loss anatomy of sub 58, wool delivery fix, tomato-tape switch

Status: **submitted** 2026-09-26 as Kaggle refs `56587176` (19:22 UTC) and `56587416` (19:35 UTC, an accidental duplicate of the same tarball). `dist/main.py` (sha256 `8578cedad51ce44c…`, plus `dist/submission.tar.gz`) is sub 58 with one line changed: the V233 sheep crew collects fertilizer only while it is not carrying wool (variant dc). The tomato switch was built and refuted. Question: sub 58 loses 38 of 120 official games against clones of our tape. What decides those games, and is any of it a market-layer lever?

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

## Part 2: the wool delivery fix (built)

**Cause.** Our evening wool lots come from V233, the six-sheep annex crew (`submission_58/dist/main.py:2041`).
- The crew carries harvested wool in its hands all day. It delivers, and V233 sells, only after every task on its row is done, including COLLECT_FERTILIZER.
- cha22, evgen and master_v3 run the same worker with exactly one line removed (the COLLECT). Their crew therefore places wool at h17 while ours places it at h20.
- Found with `tools/trace_layers.py`, which wraps every `*_PARENT` layer in a pinned replay (exact; copy attributes onto the wrappers or telemetry-reading layers change behaviour).
- Uncollected fertilizer is lost: `fertilizer_available` is a boolean, set again each night.
- The annex fires in 29 of 137 official games (15-14). In at least 6 of the 14 losses the wool deficit alone exceeds the whole loss.

**Variants** (`tools/build.py`):
- nc drops the COLLECT line (cha22's worker).
- dc collects fertilizer only while not carrying wool.
- hf is dc plus harvesting every sheep first on a wool day, delivering, and then feeding and caring. In the Madiyar world it sells at h11–12, against cha22's h17.

**Live paired bench** (`tools/bench.py`, CRN shops and weeds, both seats; seeds with a YARN_STORE among the first four shops; `runs/wool1.jsonl`, 240 worlds vs cha22, evgen, herd_safe, pop_robust, v57):

| Variant | Margin vs sub 58 | Wins (base 221) | Flips |
|---|---|---|---|
| nc | +$487 ± 76 | 237 | +16/−0 |
| dc | +$607 ± 93 | 237 | +16/−0 |
| **hf** | **+$715 ± 132** (cha22/evgen +$1,077, collecting lineages +$440–510) | 237 | +16/−0 |

Second live bench on fresh yarn seeds, against opponents not used above (`runs/wool2.jsonl`, 240 worlds vs hybrid59, pipe16, v54, sub50, shepherds):

| Variant | Margin vs sub 58 | Wins (base 211) | Flips |
|---|---|---|---|
| **dc** | **+$996 ± 134** (+$879–1,061 per opponent) | 223 | +12/−0 |
| hf | +$640 ± 118 | 209 | +12/−14 |

hf's harvest-first ordering loses 14 close games against the collecting lineages. **dc is the pick**: across both benches it gains 28 wins and loses 0.

Pinned replays of all 137 official games (`tools/pinned_sweep.py`, `runs/pin2.jsonl`; base exact 137/137): **dc +$317 ± 110/game, 16 changed, flips +7/−0** (Thai, Madiyar, trantrikien239, LR.AIML, Satoshi Nguyen, NayuNayu, Batuhan Ustun; the worst change is −$486 in a game we won by $136k). hf is +$321 ± 156 with flips +5/−0. The official env.run smoke test finishes DONE for both seats (hf vs cha22 as seat 0; dist vs pop_robust as seat 1).

## Part 3: "switch too" (refuted)

**Route follow.** Mirroring a sub-54-table clone onto its tape is exactly what `submission_58` e2 measured: ridge4 beats the mirror by +$68 ± 28, with 451 vs 447 wins on 512 fresh games. Several of the official d10–17 losses cannot be followed at all: Vaibhav, Hikaru and chocolat run our own tape, and Planned Economy runs a private one (`tools/tape_id.py`).

**Tomato tape.** All three day-11 tomato rivals (Vaibhav, Mehrdad, Knight) run our own tape with the day-11 SW block of 13 strawberries planted as tomatoes. All 41 of our tapes have that block.
- `ts` builds route r+1000 for every route (seeds and plantings swapped) and switches at step 264. V219's day-18 gate is told to ignore the day-11 tomatoes, which die on day 23, before its day 26–29 harvest. Without that, V219 never fires, costing up to −$40k in a game.
- `tf` switches only after seeing the rival plant day-11 tomatoes, which is visible by about h3–4.
- `tj` (V219 gate plus the damage to the rival's tomatoes) never fires: at day 18 our 80 units project $3.6–6.9k against a $9k bar, and the damage term is only $36–351.

| Variant | Test | Margin | Flips |
|---|---|---|---|
| ts (swap when ≥1 tomato shop) | live vs clones | −$5,829 ± 750 | +0/−58 |
| ts2 (≥2 tomato shops) | live vs clones | −$4,449 ± 732 | +0/−32 |
| tf (follow the rival) | live vs an always-swapping clone (ts as rival) | −$3,340 in the 28 worlds where it fired | +3/−8 |
| tf | pinned, 137 official games | −$28 ± 60 (Vaibhav +3.9k, Mehrdad +1.9k, KA +1.5k; ra5anchor −5.2k, qianqiu −3.6k, Knight −2.3k) | +1/−1 |

The 13 day-11 strawberry tiles are worth more than tomatoes. They produce through day 27 at strawberry prices, and day-11 tomatoes sell into the same book V219's late crop needs. Joining a rival's tomatoes gives up our strawberry edge instead of neutralising theirs.

## Part 4: rival-class gate (refuted)

The question was whether an opponent-type classifier could turn a lever on only where it pays. Clone vs non-clone needs no model: sub 60's tile-distance rule separates them exactly. So the test is whether any built lever changes sign by class.

- **hf vs dc by lineage** (wool1/wool2 benches, yarn worlds): hf − dc is +$446 ± 178 against cha22/evgen, which play identically here, with the same flips (+4/−0 each). Against the other eight lineages it is −$57 to −$443. A perfect gate is worth about $446 × 20% cha22-type rivals × 21% annex games ≈ $20 a game, with no flips.
- **Clone vs non-clone** (pin2, 137 official games):

| class | dc | hf | hf+tf | tf |
|---|---|---|---|---|
| clone (n=120) | +$370 ± 125, +7/−0 | +$389 ± 177, +5/−0 | +$401 ± 184, +6/−1 | +$11 ± 53 |
| non-clone (n=17) | −$55 ± 38 | −$159 ± 123 | −$467 ± 323 | −$308 ± 308 |

  Turning dc off against non-clones would be worth about $7 a game.

A gate needs a new lever that is positive against the DSM family. The only DSM rivals available are open-loop tapes, which cannot react to our prices, so a market lever against them can't be validated honestly before the deadline.

## Earlier next-step note (superseded by Part 2)

A reactive **wool lead**:
- From public inventory flow (the v9 RACE identity), learn the hour at which the rival's evening wool wave starts on shearing days.
- On the next shearing day, pull our planned wool lot to one turn before it, only while the quote is above base.
- Leave the lot alone against rivals that do not lead, so the town-demand recovery is kept.

The prize is bounded at about +$300/game in clone games, plus flips among the wool-led losses. Score it paired against sub 58 in live duels against a clone variant that sells wool at h17, and never on recorded tapes ([[tape-field-substitution-bias]]).
