# Kaggriculture - Submission 2

**Agent Name**: Dynamic OR Dairy & Pasture Agent (`OR_Dynamic_v2`)  
**Target File**: `submissions/submission_2/main.py` / `submissions/submission_2/submission.tar.gz` (also mirrored at root `main.py`)  
**Head-to-Head vs Submission 1**: **100.0% Win Rate** (8 Wins / 0 Losses across paired seeds and seats).

---

## 1. Direct Head-to-Head Comparison (Submission 2 vs Submission 1)

When playing head-to-head against each other, both bots trade against the **same shared market**, directly competing for town shop consumption, product prices, and market liquidity:

```
==============================================================================
PAIRED-SEED BENCHMARK: Candidate [Submission 2] vs Baseline [Submission 1]
Total Games: 8 (4 as Seat P0, 4 as Seat P1 across identical seeds)
==============================================================================
[Seed  1000 | Seat P0] Candidate: $  38,667 | Base: $  27,927 | Margin:  +10,740 | WIN  | 10.81 ms | Status: DONE
[Seed  1000 | Seat P1] Candidate: $  44,945 | Base: $  22,457 | Margin:  +22,488 | WIN  | 11.06 ms | Status: DONE
[Seed  1037 | Seat P0] Candidate: $  35,462 | Base: $  30,446 | Margin:   +5,016 | WIN  | 11.04 ms | Status: DONE
[Seed  1037 | Seat P1] Candidate: $  35,122 | Base: $  30,656 | Margin:   +4,466 | WIN  | 11.18 ms | Status: DONE
[Seed  1074 | Seat P0] Candidate: $  36,456 | Base: $  34,886 | Margin:   +1,570 | WIN  | 11.44 ms | Status: DONE
[Seed  1074 | Seat P1] Candidate: $  36,281 | Base: $  34,878 | Margin:   +1,403 | WIN  | 11.44 ms | Status: DONE
[Seed  1111 | Seat P0] Candidate: $  37,170 | Base: $  35,843 | Margin:   +1,327 | WIN  | 11.03 ms | Status: DONE
[Seed  1111 | Seat P1] Candidate: $  36,767 | Base: $  35,800 | Margin:     +967 | WIN  | 11.24 ms | Status: DONE

==============================================================================
STATISTICAL BENCHMARK SUMMARY (Bradley-Terry / Elo Focus)
==============================================================================
Head-to-Head Win Rate: 100.0% (8 Wins / 0 Ties / 0 Losses)
95% Confidence Int:    [67.6%, 100.0%]
Median Margin:         +$3,018
Average Turn Latency:  11.15 ms (Budget: 1,000.0 ms)
Errors / Forfeits:     0/8
==============================================================================
```

---

## 2. Why Submission 2 Outperforms Submission 1

1. **Town Scarcity Arbitrage (Cows & Sheep)**:
   - In head-to-head play, both agents produce crops, which depresses crop prices.
   - However, **Submission 2 produces Milk and Wool** via its Pasture Hub, capturing town demand surges from Pizza, Ice Cream, Smoothie, and Yarn shops that Submission 1 ignores.
2. **Capital Efficiency (No SE Quadrant Burn)**:
   - Submission 1 burns \$4,000 unlocking the 4th quadrant (SE) late in the season, which ends up as idle bare dirt.
   - Submission 2 evaluates the Capital Hurdle Rate, skips the \$4,000 SE quadrant, and reinvests that \$4,000 into livestock and daily farm hands.
3. **Zero Dead Capital**:
   - Submission 1 had an inventory lock that froze \$1,920 in unplanted melon seeds.
   - Submission 2 continuously recalculates $\text{NPV}_i(d)$ and only purchases seeds that are planted immediately.

---

## 3. How to Submit to Kaggle

```bash
kaggle competitions submit kaggriculture -f submissions/submission_2/main.py -m "Submission 2: Dynamic OR Dairy & Pasture Agent"
```
Or via root:
```bash
kaggle competitions submit kaggriculture -f main.py -m "Submission 2: Dynamic OR Dairy & Pasture Agent"
```
