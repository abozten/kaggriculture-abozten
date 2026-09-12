# Submission 20 — V37 with a reactive sale lead

Base: Ahmed Berat Özer's **V37 "More Yield, Smarter Labor"** (Apache-2.0, source
SHA256 `94c1c2c0…5bc4c`, all upstream notices retained in `main.py`). The two other
new public notebooks, *Master Engine V3* and *Dynamic Route Agent*, embed a
byte-identical copy of V37, so there was one agent to beat, not three.

Not submitted. `submission.tar.gz` holds the single `main.py`.

## Why V37 is the base

Live reacting duels, both seats, official engine 1.32.7:

| V37 vs | seeds won | mean margin |
|---|---|---|
| submission 16 (our best) | 26/28 | +$2,370 |
| twocoins / frontier / econ | 12/12 each | +$6.2k to +$6.8k |
| ahmed_new (EXP-167) | 12/12 | +$53,836 |

## The lever: sale-lead horizon

V37 reserves stock against its tape's planned SELLs up to 4 turns ahead (steps
288–696, capped at 72-step blocks, WHEAT excluded). Against a same-route rival,
whoever sells first takes the better price. Fixed horizons form a strict
rock-paper-scissors: a slightly longer lead beats any shorter one (h5<h6<h8<w10<w12<w16<w24),
but very long leads crash your own price (w48 loses to V37 itself).

So the horizon is **reactive**:

1. Rival per-item sales are recovered exactly from public data:
   `Δinventory + town demand(step-1) − our own filled sells`
   (demand alignment verified: 0 mismatches over 5,786 cells).
2. Each rival sale is matched to the next planned SELL of that item in our tape; the
   gap is the rival's lead. Learned over steps 288–600, only while tile similarity ≥ 0.90.
3. Horizon = `clamp(lead + 2, 8, 26)`, but stays at V37's native 4 when the rival
   leads by ≤ 2 (non-front-running chassis like twocoins/frontier/econ).
4. Also: no 72-step block cap, WHEAT included, reservation window extended to 708.

Detector readings: V37 → 4, w8 → 8, w16 → 16, w24 → 24, twocoins → 2, frontier/econ → 1.

## Results (`eval_v37.py`)

| sub 20 vs | seeds | won | mean margin |
|---|---|---|---|
| V37 | 10 | 10/10 | +$2,690 |
| V37, held-out seeds 14–27 (ungated variant) | 14 | 14/14 | +$2,236 |
| w8 (fixed 8) | 10 | 10/10 | +$2,049 |
| w24 (fixed 24) | 10 | 10/10 | +$505 |
| ungated reactive | 10 | 0/10 | −$61 |

Against the non-mirror field (sub 16, twocoins, frontier, econ; 12 seeds each), paired
with V37 on the same seeds: **0 outcome flips, −$69 mean margin**.
Ungated, that cost was −$608; the quiet tier recovers it.

Callback time: mean 0.89 ms against V37's 0.76 ms. The max (~65 ms) is V37's terminal planner, unchanged.

## Limits

* Every opponent here is local. Fixed-horizon front-runners are my constructions of what
  the ladder will likely copy next. A rival that changes its lead mid-game, or runs a
  different route, only shows up as a noisy lead estimate. The cap of 26 bounds the damage.
* The margin over V37 is ~2.5% of score. That is decisive head-to-head, because
  mirror games are close, but it is not a production gain.
