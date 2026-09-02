# Kaggriculture - Submission 1

**Agent Name**: Operations Research Full-Rule Baseline (`OR_FullRule_v1`)  
**Target File**: `main.py` / `submission.tar.gz`  
**Size**: 26.3 KB (`main.py`) / 6.2 KB (`submission.tar.gz`)  
**Evaluation Status**: 100% Win Rate (6/6 episodes), Mean Bank: **$48,032**, Median: **$47,290**, Peak: **$51,720** vs Starter Baseline ($3,457).

---

## 1. Submission Structure

- `main.py`: Fully self-contained submission file adhering to the Kaggle simulation interface (`def agent(obs)`).
- `submission.tar.gz`: Gzipped tar archive containing `main.py` at root.

---

## 2. Included Mechanisms

1. **Livestock Husbandry Engine (Goose Cluster)**:
   - 4-coop cluster adjacent to the shed at `(3, 4)`, `(4, 3)`, `(3, 3)`, `(2, 4)`.
   - Proactive feed purchase: maintains 8–10 wheat units in shed from Day 0.
   - Collocated action execution: `FEED` -> `CARE` -> `HARVEST` -> `COLLECT_FERTILIZER`.
   - Banked care bonuses generate **2 eggs/day/goose**; free daily fertilizer collection generates **1 fertilizer/day/goose**.
2. **Crop Portfolio & Elasticity Management**:
   - Seasonal Melon cultivation capped to 24 plants (~144 melons) to capture high margins ($200–$250/unit) without triggering quadratic market collapse.
   - Dynamic mid-to-late season transition to town-responsive Carrots and Wheat.
   - Hard Day 27–29 cutoff: zero new plantings, full terminal harvest, and complete shed liquidation before turn 720.
3. **Town Shop Demand Forecasting**:
   - Live tracking of `obs["town"]["unlocked_shops"]` to capture quadratic `hinge` price surges on Carrots, Eggs, and Wheat.
4. **Labor Capacity Sizing**:
   - Optimal Fibonacci hiring ($1, 1, 2, 3, 5, 8\dots$) sizing farm hands ($1$ to $6$) proportional to farm acreage.

---

## 3. How to Submit to Kaggle

### Option A: Direct Single-File Submission (Recommended)
```bash
kaggle competitions submit kaggriculture -f main.py -m "Submission 1: OR Full-Rule Baseline"
```

### Option B: Tarball Submission
```bash
kaggle competitions submit kaggriculture -f submission.tar.gz -m "Submission 1: OR Full-Rule Baseline"
```

### Option C: Web UI
1. Navigate to the competition submissions page: `https://www.kaggle.com/competitions/kaggriculture/submissions`
2. Click **"Submit Prediction"** or **"Upload Agent"**.
3. Upload `main.py` or `submission.tar.gz`.

