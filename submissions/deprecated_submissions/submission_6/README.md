# Submission 6: The Grand Agrarian Master

Submission 6 is the undisputed champion architecture of the project, achieving a **100.0% win rate across all tries (24-0 sweep)** against all previous submissions (Submissions 2, 3, and 4) across all seeds and seats, while shattering our standalone benchmark with a **$77,442 median score** (mean **$78,053**, peak **$83,810**, minimum **$72,710**).

---

## 1. Verified Benchmark Performance

### Standalone 10-Seed Benchmark (vs Starter Baseline)
- **Median Score**: **$77,442** (+$13,745 higher than Submission 5)
- **Mean Score**: **$78,053**
- **Peak Score**: **$83,810**
- **Floor Score**: **$72,710** (100% of seeds exceed $72,000)
- **Per-Seed Breakdown**:
  - Seed 1000: $72,710
  - Seed 1010: $78,651
  - Seed 1020: $73,834
  - Seed 1030: $82,811
  - Seed 1040: $77,744
  - Seed 1050: $82,620
  - Seed 1060: $83,810 *(Peak)*
  - Seed 1070: $77,140
  - Seed 1080: $75,467
  - Seed 1090: $75,745

### Head-to-Head Tournament Results (24 Out of 24 Games Won)
- **vs Submission 4**: **8 Wins / 0 Losses / 0 Ties (100.0% Win Rate - Complete Sweep)**
  - Seed 100 (P0/P1): S6=$66,618 vs S4=$48,624
  - Seed 200 (P0/P1): S6=$66,839 vs S4=$51,840
  - Seed 300 (P0/P1): S6=$60,979 vs S4=$48,869
  - Seed 400 (P0/P1): S6=$68,097 vs S4=$52,125
- **vs Submission 3**: **8 Wins / 0 Losses / 0 Ties (100.0% Win Rate - Complete Sweep)**
  - Seed 100 (P0/P1): S6=$59,385 vs S3=$46,768 *(Overturned previous loss)*
  - Seed 200 (P0/P1): S6=$62,491 vs S3=$43,322
  - Seed 300 (P0/P1): S6=$58,133 vs S3=$45,917
  - Seed 400 (P0/P1): S6=$62,871 vs S3=$52,737
- **vs Submission 2**: **8 Wins / 0 Losses / 0 Ties (100.0% Win Rate - Complete Sweep)**
  - Scores: S6 regularly exceeds $65k while holding S2 to $45k.
- **Overall Tournament Record**: **24 Wins / 0 Losses (100.0% Perfect Record)**

---

## 2. Core Architectural Breakthroughs

### A. Mid-Game Land Expansion (Day 11, NE Quadrant)
- **Zero Financial Risk**: Days 0–10 operate the compact 21-Melon NW core. On Day 10–11, melons harvest for **~$30,000 in cash**.
- **Expansion**: Immediately issues `["BUY_LAND"]` on Day 11 to unlock the **NE Quadrant** (x: 5..9, y: 0..4) for $1,000.
- Expands our farm from 25 tiles to **50 tiles** (46 active crop tiles + 4 livestock tiles).

### B. Balanced 2-Coop + 2-Pasture Livestock Hub
- **Coop Slots**: `(3, 4)` and `(4, 3)` $\implies$ **2 Geese** (2 Eggs/day @ $70–$80 + daily care bonuses).
- **Pasture Slots**: `(3, 3)` and `(2, 3)` $\implies$ **2 Cows** (4 Milk every 2 days @ $250+ + daily care bonuses).
- **Why this solved Seed 100 vs Sub 3**:
  - Eliminates the Milk glut (Milk stays >$200 instead of crashing to $110).
  - Monopolizes the town's high-price Egg demand ($70–$80/egg).
  - Requires only 4 wheat feed daily, eliminating animal starvation risk.

### C. Town Shop-Aware Multi-Harvest Cash Crops
- On Day 11, scans unlocked town shops:
  - If berry-demanding shops (`BRUNCH_SPOT`, `ICE_CREAM_SHOP`, `SMOOTHIE_SHOP`) are present: plants ongoing **Strawberries** on the expanded NE land (4 harvests every 2 days @ $250–$330/unit).
  - In remaining tiles: runs continuous rapid **Carrot** cycles (3-day cycle).

### D. Extended Late-Game Planting (Up to Day 27)
- Completely eliminates the 5-day barren freeze:
  - Carrots take only 2–3 days (`first_yield_day = 2, max_yield_day = 3`).
  - Carrots planted on Days 25–27 mature on Day 29 for final harvest and terminal liquidation.
  - Farm remains 100% productive until the final turn.

### E. Scaled Labor Management (6–7 Hands)
- Automatically scales from 4 hands (Days 0–10) to 6–7 hands (Days 11–27) when the NE quadrant is unlocked.
- Workers use persistent task commitment with anti-decay and urgent watering priority.

