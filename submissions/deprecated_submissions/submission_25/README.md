# Submission 25: sub 24 that actually runs its opening guard, plus a route-9 router on five YARN pairs

## 1. Bug fix: the opening guard never ran on Kaggle

Kaggle runs the **last callable in the file's globals** (`kaggle_environments.agent.get_last_callable`).
Sub 24's wrapper did `_OG_PARENT=agent` and then `def agent`. The redefined `agent` kept its
old dict position, so `_OG_PARENT` (sub 23 unwrapped) was last. **Live sub 24 was sub 23.**
The fix is the file's own idiom, `agent=globals().pop('agent')`, after the wrapper.
The Kaggle loader now resolves to the wrapped agent. Every earlier local evaluation imported
the module and got the wrapper, so those numbers are valid for the intended agent.

Live sub 24 went 55–25. Seven of its 25 losses were −$36k to −$69k, and every one of those
had **0–1 hands at step 30**: step-2 cash starvation. The new ladder opening 13/10/30 caused
five of them. Reproduced with Kaggle-style loading (`rl/routes/kaggle_duel.py`, vs V38 forced to each opening, seed 100003):

| rival opening | sub 23 (= live sub 24) | sub 25 |
|---|---|---|
| B13 B10 S30 | 0 hands, −40,041 | 3 hands, +8,889 |
| B13 B8 S20 | 0 hands, −40,041 | 3 hands, +1,622 |
| B13 B17 S30 | 1 hand, −34,282 | 3 hands, +8,889 |
| B13 B18 S18 | +959 | +1,018 |
| B13 B30 S30 (public) | +990 | +1,018 |

The other losses are near-mirrors (−$66 to −$1,884, sale-layer timing) plus a few
different lineages (−$3.5k to −$10k).

## 2. Router: route 9 on five YARN_STORE shop pairs

V38 picks its route from the first two shops unlocked by step 144. Only YARN_STORE pairs map to
routes 1–12; everything else uses route 0.

**Search** (`rl/routes/census.py`, `route_eval.py`): shop census over 2,400 seeds, then all 13 routes vs sub 24
on 6 seeds per pair (61 pairs, 4,758 games).
- Route 0 is the right choice on every non-YARN pair.
- On YARN pairs, route 9 often wins the margin, even though it ends with less money. It is a counter to V38-style opponents.

**Held-out validation** (`rl/routes/validate.py`, 12 unseen seeds × both seats per pair):

| pair | vs V38 | vs sub 23 | vs sub 24 | kept |
|---|---|---|---|---|
| YARN+FARMERS_MARKET (1→9) | +3,828, 24/24 | +4,446 | +4,419 | yes |
| YARN+PET_CAFE (10→9) | +2,893, 24/24 | +3,759 | +2,484 | yes |
| BRUNCH_SPOT+YARN (4→9) | +1,277, 22/24 | +2,464 | +2,436 | yes |
| PET_CAFE+YARN (5→9) | +1,041, 16/24 | +2,978 | +2,952 | yes |
| FARMERS_MARKET+YARN (5→9) | +778, 15/24 | +2,837 | +2,809 | yes |
| SMOOTHIE_SHOP+YARN | −1,348 | +403 | +376 | no |
| YARN+SMOOTHIE_SHOP | −644 | +982 | +955 | no |
| YARN+PIZZA_SHOP | −338 | +830 | +803 | no |
| BAKERY+YARN | −200 | +1,435 | +1,407 | no |

Only pairs that were positive against all three opponents were changed.
These five pairs cover about 6% of seeds. The diff from sub 24 is one line.

Fresh-seed smoke test vs V38 (Kaggle loader, 4 unseen changed-pair seeds): sub 25 averages +$3,035, sub 23 +$2,640.

## Files
`main.py` (sub 24 + loader fix + router line), `policy_cpp.txt`, `submission.tar.gz`.
