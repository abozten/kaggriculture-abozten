# Submission 54: sub 53 + night-room guard (`nr4`)

Submitted 2026-09-25, Kaggle ref 56545972.
`dist/main.py` sha256 `53d441005170923d…`, byte-identical to `submission_53/build/nr4/main.py`.

## What

`submission_53/dist/main.py` (sub 53, unchanged) + `submission_53/src/nr_layer.py` as the outermost layer.

At hour 23 the layer estimates the night total: the shed after this step's market plus what the units carry. If that would pass the 100-item shed cap, it trims the hour-23 `BUY_PRODUCT` feed-wheat and fertilizer orders (fertilizer first) and re-issues them at hour 0. See the sub 53 README for the leak audit behind it.

## Evidence (paired vs sub 53, identical games)

| set | n | margin | own |
|---|---|---|---|
| audit seeds 7300001+ / 7500001+ | 224 | +$167 ± 20 | +$107 ± 13 |
| holdout h1, seeds 8800001+ | 256 | +$111 ± 17 (wins 224 → 228) | +$68 ± 10 |
| ladder bench: 63 real ladder worlds × 2 seats | 126 | +$117 ± 27 | +$73 ± 21 |

About the ladder bench:
- `submission_53/tools/ladder_bench.py` takes each replay's `info.seed` and its identified opponent, and plays that world locally.
- It reproduces all 17 exact-opponent ladder games to the dollar.

Measured and not shipped (see the sub 53 README):

| variant | result |
|---|---|
| milk in the armed dump | −$72 ± 19 |
| SELL slot reordering | about −$200 |

Smoke test: official `env.run` on the tarball contents; both seats DONE.

## Rebuild

    python submissions/submission_53/tools/build.py nr4   # -> submission_53/build/nr4/main.py (same bytes)
