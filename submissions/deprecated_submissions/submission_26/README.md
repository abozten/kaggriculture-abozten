# Submission 26: sub 25 plus two tricks copied from the teams that beat sub 24

Built from the 55 ladder losses of the sub 24 re-upload (94–55 against opponents around 2850).
Every loss was replayed in the exact C++ engine (`rl/engine`), which reproduces each real margin to the dollar.

## Where sub 24 loses

| group | losses | mean margin | what decides it |
|---|---|---|---|
| V38 mirror, same route | 43 | −$2,027 | we lead to day 15, then lose on eggs and wheat |
| other lineages | 10 | −$5,387 | different plans |
| V38 on another route | 2 | | |

Money breakdown of the 43 mirror losses (`tools/money_anatomy.exe`):

* **11 games: geese instead of cows.** At step 150 the opponent buys 2 geese instead of the tape's 2 cows,
  builds coops at the two pasture sites, and harvests eggs. That's −$3.4k to −$5.7k in eggs against us,
  offset by only $0.4–1.2k in milk. It happened only when both day-6 shops were in {Bakery, Brunch, Farmers, Pet café}.
  Seen from Setu Chokshi, kay.liechtenstein, "Kaggriculture Agent", lucaskna, Yoshihiro Hatakeyama, Driz Lo and others.
* **Most of the rest: wheat.** Their net from wheat beats ours by $300–2,000. Phoenix750 runs a wheat pump:
  it buys 48–89 wheat on every town-consumption step and sells it back the next step, netting about +$2k.

The route lever is used up. In a closed-loop payoff matrix (13×13 routes × 64 shop pairs, 520k games,
`tools/router_br.exe`), route 0 beats every alternative on the 49 non-YARN pairs against the ladder field
(96% route 0). On YARN pairs route 9 is the best response, which sub 25 already plays.
In-plan macro levers (sales horizons, feed, fertilizer, R51, V231, V233) are worth only a few hundred
dollars per loss (`tools/loss_oracle.exe`).

## Changes (two wrappers appended after the opening guard)

1. **Goose variant.** At step 150, if both shops are in {Bakery, Brunch, Farmers, Pet café, Yarn}, the tape's
   BUY_ANIMAL COW becomes GOOSE. The carriers build a coop instead of a pasture and place geese. On those
   sites, CARE with a nest of 3 or more becomes HARVEST, and the extra eggs are added to the tape's sales.
2. **Wheat pump.** From step 360 to step 710, on each step divisible by 4, when a wheat-consuming shop is
   unlocked and no wheat order is already queued: buy up to 90 wheat (keeping 10 shed slots free and $3,000
   cash), then sell it on the next step. Town consumption happens after the market clears, so the sale lands at
   the post-consumption price and the market ends up where it would have been.

Parameters were tuned on seeds 7,000,000+. All numbers below use other seeds.

## Evidence

Closed loop, exact engine, both seats, 4,000 seeds from 9,000,000:

| sub 26 vs | games | win | mean margin |
|---|---|---|---|
| sub 25 | 8,000 | 95.8% | +1,204 (se 18) |
| sub 24 | 8,000 | 97.2% | +1,449 (se 19) |
| sub 25 + goose only | 8,000 | 96.5% | +486 |
| sub 25 + pump only | 8,000 | 27.6% (67% ties) | +514 |

Goose alone: +$2.0–3.1k with 92–100% wins on each of the 16 qualifying pairs, plus Bakery+Yarn at +$1.7k.
It loses up to $7k on Ice cream, Pizza and Smoothie pairs, which is why the shop condition matters.

Recorded ladder opponents (open-loop tapes):

| field | sub 25 | sub 26 |
|---|---|---|
| 332 tapes | +9,159, 302 wins | +9,712, 307 wins |
| 55 sub 24 re-upload losses | −2,631, 0 wins | −1,435, 16 wins |
| 16 sub 25 losses | −2,020, 0 wins | −1,996, 4 wins |

## Parity

The Python wrappers mirror `Agent25::goose_layer` / `pump_layer` (`rl/engine/core/agent25.hpp`,
data `rl/engine/data/sub26.txt` = sub25 + `GOOSE 150 151` + `PUMP 360 710 90 10 3000`).
Eight recorded Python games (`rl/engine/traces/*submission_26*`, including vs sub 25 and V38 in both seats)
pass `validate_agent` with zero action mismatches. The same traces fail with sub-25 data, so the layers really ran.
`kaggle_environments.agent.get_last_callable` resolves to the pump wrapper.
