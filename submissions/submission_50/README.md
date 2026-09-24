# Submission 50: Herd-Safe v3 base + Sub39 wheat pump / MPC

## Why

Subs 40–49 were each chosen on duels against sub 39. Measured against the public field, every one of
them regressed (`tools/gauntlet.py`, 6 external agents × 6 seeds × both seats):

| sub | W/72 | mean margin |
|---|---|---|
| 39 | 45 | +139 |
| 40 | 16 | −967 |
| 47 | 33 | −79 |
| 48 | 33 | −74 |
| 49 | 33 | −93 |

Sub 39 itself loses to the two newest public agents, herd-safe v3 (1/12) and population-robust (2/12).
Herd-safe v3 is sub 39's own base (same V38/Herd-Safe chassis to line ~6595) plus later public layers:
a 4-turn rival-sale forecast, exact order-book reordering, a tomato-EV gate, fertilizer and seed guards,
risk-aware feed, and a larger terminal planner. Sub 39's own value is its tail: the wheat pump and
the MPC sale controller.

## What

`main.py` = `src/herd_safe_v3_base.py` (unchanged, Apache-2.0, see `NOTICE.txt`) + `agent =
herdsafe_forecast_agent` + `src/sub39_tail.py` (sub 39 lines 6597–7068, unchanged). No other names
collide.

## Evidence (all 0 errors)

Selection, fresh seeds 7700001+ (8 seeds × 2 seats per cell):

| variant | herd_safe | pipe16 | pop_robust | sub39 | v57 | wonderful | ALL |
|---|---|---|---|---|---|---|---|
| hs (herd-safe as is) | mirror | 16/16 +1597 | 14/16 +478 | 11/16 +758 | 16/16 +1235 | 16/16 +1442 | 74/96 +918 |
| **hs39 (shipped)** | 15/16 +656 | 16/16 +2129 | 14/16 +1019 | 14/16 +1441 | 16/16 +1842 | 16/16 +2063 | **91/96 +1525** |
| hs39np (no pump) | 15/16 +102 | 16/16 +1664 | 14/16 +538 | 11/16 +845 | 16/16 +1307 | 16/16 +1535 | 88/96 +999 |

Holdout, seeds 9100003+, hs39 only, three opponents never used in selection:
ahmetberat 16/16 +8535, fsv2 16/16 +1878, herd_safe 16/16 +1028, pop_robust 14/16 +712,
sub48 16/16 +1631, sub49 14/16 +856, v50 16/16 +1931. **Total 108/112, +2367.**

Limits: the public agents are a proxy for the ladder; the top teams (DSM, DECEM, …) are not public.

## Build / test

    python tools/build_submission.py              # hs39 -> dist/main.py + dist/submission.tar.gz
    python tools/build_submission.py --variants   # hs, hs39, hs39np -> build/
    python -m pytest -q tests/test_sub50.py

`dist/main.py` sha256 `95d8a51b8a8d16e912cf8195aa204b37196c8c162aeb939aa44e64b3a6d7a4ae`.
