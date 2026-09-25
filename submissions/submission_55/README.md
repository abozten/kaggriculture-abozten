# Submission 55 (research): where the next rating is

No submission yet. This folder holds the 2026-09-25 field study and its tools. The study asks where the top of the ladder gains against the opponents we can only tie.

## Findings

**1. The ladder splits by code lineage.**
- We identify ladder seats by exact action-prefix match against every public agent (`tools/fieldscan.py`, 512 games, the 359 teams rated 2500+).
- Every public-lineage team (cha22, herd-safe/sub 50, v57, harvest_ledger, fsv2, pop_robust…) sits at 2500–2710.
- Every team above about 2710 runs private code (790 seats, median 2895).
- Sub 53 at 2570 is a mirror of that band: per 3-day block, its item revenue matches its clone opponents' within about $100.
- Its median margin against 2400–2600 teams is only +$0.5k.

**2. Same opponents, same worlds: top teams beat the clones by $22k; we beat them by $0.3k.**
- Top-12 games against exact public clones reproduce locally from `info.seed` (38/38 to the dollar, `tools/race.py`).
- Sub 54 then plays the same clone code in the same seat on the same seed.
- Shop draws diverge after day ~3, because weeds share the shop RNG, so the item split below is taken within each game.

| 13 exact-clone worlds | top team | sub 54 |
|---|---|---|
| margin vs clone | **+$22.5k** (13/13) | +$0.3k (11/13) |
| own money | +$13.4k higher | |
| clone's money | −$8.7k lower | |

The 24 fork-opponent worlds show the same thing: gap $19.3k ± 1.6k.

The within-game margin gap, by item:

| item | margin gap |
|---|---|
| tomato | +$8.6k |
| strawberry | +$6.8k |
| eggs | +$6.1k |
| wool | +$3.9k |
| carrot | +$3.6k |
| milk | +$1.2k |
| melon | −$2.5k |
| hires + land | −$4.2k |

**3. Ladder-wide, shop-controlled** (69 top-vs-mid games vs sub 53's 67 games against the same kind of opponents; OLS on the counts of all 8 shops):

| item | top team's own | its opponent's |
|---|---|---|
| eggs | +$5.6k ± 0.7k | −$0.2k |
| tomato | +$5.0k ± 1.0k | −$0.6k |
| strawberry | +$3.8k ± 1.8k | −$1.8k |
| carrot | +$2.5k ± 0.6k | −$1.2k |
| wool | −$1.1k | **−$4.2k ± 1.6k** |

**4. How the clone is suppressed: delivery timing, not sale rules.**
- Our tape harvests premium goods 8–10 steps before it delivers them. The units carry the lot while doing other chores.
- The clones share that schedule, so every lot ties unit by unit (`tools/racetrace.py`).
- DSM's units deliver as they go. It sells at hour 0 and right after each town drain, and cha22 then sells into the lower book: $145 vs $110 per strawberry.
- Upper bound (`tools/oracle_delivery.py`): an engine patch that sends only our seat's harvests straight to the shed.
  - **+$4.4k ± 0.2k margin** against all five lineages; wins 90 → 96 of 100; own money −$0.4k.
  - By item: wool +$2.1k, strawberry +$1.6k, milk +$1.1k, eggs 0.

**5. The tape can't realize it.**
- `submission_53/src/dd_layer.py` detours a carrying unit to the shed and replays its queued commands.
- Ungated, it lost feeds and a PLACE COW at day ends (−$29k in one game).
- With a tape-slack gate it barely fires: +$105 ± 85 (n=36).
- Labor is saturated (see memory: tape saturated).
- The top teams are not tape agents: command agreement between their own same-shop-pair games falls to about 2% by day 11 (`tools/selfconsist.py`, archive 09-22/23). So their tapes can't be harvested either.

## Options

1. **Closed-loop labor plan that delivers as it goes** (the real gap).
   - Target: about $4k from delivery, plus about $10–15k from eggs, tomato and carrot on SE-day-10 land.
   - This is the sub 52 direction, now with exact measuring tools: ladder-world reproduction, per-unit race logs, and oracle patches for single sub-goals.
2. **Selective courier hand: built and refuted** (`submission_53/src/ch_layer.py`).
   - One extra hand harvests the ready pastures at dawn and PLACEs the lot at the shed.
   - The parent is shown an observation without the courier, so its hand-count checks keep working.
   - Paired vs sub 54 (8 seeds × 4 lineages × 2 seats, n=64 each): every variant loses, and it gets worse with more hires.

     | variant | margin | own |
     |---|---|---|
     | ch10 | −$1.4k ± 0.1k | −$2.4k (rival −$1.0k) |
     | chT, priced at yesterday's hire count | −$0.3k | |
     | chT6, fewest hires | −$0.1k ± 0.07k | |

   - Why it loses:
     - A hire's true cost is fib(the parent's total hires that day), $377–987, because the parent keeps hiring until hour 6.
     - The parent holds wool to its own schedule, so wool, the oracle's biggest item, never moved.
   - A name trap for future layers: the base already uses the globals `_CH_*`, and reusing them made the agent call itself forever. Check a prefix with grep against `build/nr4/main.py` first.

## Tools

| tool | what it does |
|---|---|
| `tools/crawl.py` | episode-graph crawl by submission id (the API lists any team's episodes and both agents' submission ids) |
| `tools/bands.py` | our results by opponent rating band |
| `tools/fieldscan.py` | stream replays: identify both seats, add per-seat anatomy with per-item market cash, delete the raw file |
| `tools/fieldreport.py`, `tools/tvm.py` | group anatomy; top-vs-mid vs sub 53 decomposition |
| `tools/race.py` | exact per-unit market log of a ladder replay (replays the recorded actions on its seed) |
| `tools/race_local.py` | the same for local games |
| `tools/sameworld_items.py`, `tools/racetrace.py` | same-world item split; turn-level race of one item |
| `tools/oracle_delivery.py` | upper bound of instant delivery (engine patch for one seat; `o1:ITEM+ITEM` variants) |
| `tools/tapeday.py`, `tools/harvload.py`, `tools/passby.py`, `tools/layout.py` | when our tape hires, harvests and carries |
| `tools/selfconsist.py` | are the top teams tape agents? (top-10 replay archive) |

Data lives in `runs/`: the crawl (49,682 episodes), the field scans, race logs, oracle runs and the leaderboard CSV. The top-10 archive (25k replays) is in `other_people/new0925/top10_archive`.
