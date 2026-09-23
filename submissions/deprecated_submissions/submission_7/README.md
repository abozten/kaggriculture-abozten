# Submission 7: The Continental Land Baron

Submission 6 never bought more than one extra quadrant. Submission 7 buys all
three, and rebuilds the economy around what the market actually pays for.

**30-seed benchmark vs the built-in `starter`** (seeds `1000..1090` step 10 plus
`2000..2703` step 37, identical set for both agents):

| | Submission 6 | Submission 7 | Δ |
|---|---|---|---|
| Median | $76,702 | **$118,438** | **+54%** |
| Mean | $76,124 | **$119,003** | **+56%** |
| Worst seed | $59,709 | **$87,331** | **+46%** |
| Best seed | $83,810 | $150,354 | +79% |
| Win rate | 30/30 | 30/30 | — |

Submission 7's *worst* seed beats Submission 6's *best* seed.

**Head-to-head, 6 seeds each (seeds 100–600):**

| Opponent | Record | S7 median | Opponent median |
|---|---|---|---|
| Submission 2 | **6/6** | $86,220 | $40,294 |
| Submission 3 | **6/6** | $89,487 | $43,212 |
| Submission 4 | **6/6** | $115,106 | $39,250 |
| Submission 5 | **6/6** | $108,558 | $42,496 |
| Submission 6 | **6/6** | $112,630 | $39,958 |

**30 wins, 0 losses.** Note the opponents' scores roughly halve compared to
their solo benchmarks: S7's volume moves the shared market against them.

---

## 1. The finding that drove the rewrite

Instrumenting an S6 game showed that at the final turn *every* product still
traded **above** its base price:

```
WHEAT 44  CARROT 47  TOMATO 82  STRAWBERRY 272  MELON 194
EGG 58  MILK 254  WOOL 253  FERTILIZER 80
```

Market inventory ends *below* the neutral point `I0` on almost everything —
wool finished 509 units short and never dipped under $200, because nothing on
either farm produced a single unit of it. The town drains the market faster
than a 50-tile farm can refill it.

So the binding constraint was supply, not demand, and S6 was leaving the whole
back half of the board locked.

## 2. What changed

### Full four-quadrant expansion
The day-11 melon harvest lands ~$20k. That pays for NE ($1k), SW ($2k) and SE
($4k) in one go — 25 tiles becomes 100 — with cash left for seed and stock.
Buying earlier was tested at days 0 and 4 and is *worse*: the melon core needs
the entire opening bankroll, and starving it costs more than the extra acreage
returns.

### An explicit market model
`market_price()` replicates the environment's price curve exactly (base, `I0`,
per-side shape function and derived amplitude), and `MarketModel` derives the
town's per-product consumption rate from `town.unlocked_shops`. Planting,
stocking and selling are all priced against *projected* inventory rather than
hand-tuned thresholds, so the farm re-plans itself around whichever shops the
town happens to roll — sheep only when someone is buying wool, berries only
when someone is buying berries.

### Marginal-value crop allocation
Empty tiles are filled greedily by $/tile-day, re-pricing after each allocation
so the mix diversifies away from any crop it is about to glut. Short-cycle
crops are placed nearest the shed, where replant-and-cart traffic is heaviest.
Melon needs no special case any more — the model caps it on its own, because
melon has the steepest glut curve in the game (`sq`, amp 0.01).

### CARE is the highest-value action on the board
S6 was caring for about 5 of its 12 animals per day. `CARE` banks +1 unit per
fed-and-cared day, paid out on the next scheduled production — a sheep on a
3-day interval yields **4 wool per production instead of 1**. Raising CARE's
priority and letting hub chores that need nothing carried spill into the
general work pool (any passing unit can take them) moved the median from $92k
to $111k in one step.

### Fertilizer goes on the berries, not to market
Fertilizer doubles an ongoing crop's scheduled production and stays active for
three days, so one application covers two strawberry harvests. At ~$250 a berry
against ~$90 of fertilizer this is the best trade available: a working reserve
is withheld from the market and applied on the actual production schedule
(`next_production_day`). Worth roughly +$7k median.

### Alternate-day watering
A plant only dies after two consecutive dry days, and watering only adds yield
inside the bonus window. Watering exactly when it pays — or when the plant is
one day from dying — frees about a quarter of all watering actions. Tested
against watering everything daily: better mean and a much better floor.

### Labor and logistics
Hands are Fibonacci-priced, so 13 hands cost $609/day while a 15th alone costs
$987. Units scale 4 → 13. Loaded units run mid-day shed drops; the shed is sold
down before the end-of-day deposit so the 100-item cap stops discarding
harvest; and on the final day everything still in hand is hauled in while it
can still be sold (the end-of-day drop happens *after* the last market tick, so
produce left in a unit's hands at step 719 is dead money).

## 3. Things that were tried and lost

Recorded so they aren't re-attempted:

- **Zoned dispatch** (a contiguous home strip per unit). Plain nearest-task
  greedy beat every zone-penalty setting tested — $106k vs $83k.
- **Buying land on day 0 or 4** — $83k / $94k vs $106k for day 11.
- **Buying fertilizer** from the market. Application is labour-bound, not
  supply-bound; it just burns market-order slots. $107k vs $118k.
- **A second melon wave** (`MELON_LAST_DAY = 13`). Slightly better median,
  clearly worse mean and floor.
- **20-slot livestock ring** and **15 hands** — both go cash-negative mid-game
  and the farm stops replanting.

Two bugs found by instrumentation were worth more than any tuning:

- The hub crew picked an animal up at the shed and immediately **dropped it
  back** (livestock counted as drop-worthy cargo), so *no animal was ever
  placed*. Sub 6's four animals were ~$28k of its $77k.
- `SELL WHEAT` / `BUY_PRODUCT WHEAT` churned every single turn because wheat
  carried by the hub crew wasn't counted as ours: $32.5k spent buying back
  wheat we already had.

## 4. Layout

Shed access is the four centre tiles `(4,4) (5,4) (4,5) (5,5)`. The livestock
ring wraps it, NW core first so it works from day 0, then outward as quadrants
unlock:

```
        (4,2)(5,2)          ring 2
   (3,3)(4,3)(5,3)(6,3)     ring 1/2
(2,4)(3,4)[SHED ][6,4](7,4)
(2,5)(3,5)[SHED ][6,5](7,5)
   (3,6)(4,6)(5,6)(6,6)
        (4,7)(5,7)
```

16 slots are used once the board is open (`HUB_LIMIT`); coops take geese,
pastures take cow or sheep chosen from live prices.

## 5. Files

- `main.py` — the agent (single file, no dependencies beyond the stdlib).
- `submission.tar.gz` — packaged for `kaggle competitions submit`.
- `../../eval_sub7.py` — reproduces every number on this page
  (`python eval_sub7.py bench` / `h2h` / no argument for both).

`agent` is deliberately the **last** callable defined in `main.py`:
`kaggle_environments.get_last_callable` loads a file agent by taking the last
callable in the module, so anything defined after it silently becomes the entry
point instead.

Runtime is ~19 ms/turn for both agents plus environment overhead, well inside
the 1 s `actTimeout`. The agent adapts to non-default `boardSize` and falls back
to a no-op turn rather than throwing.
