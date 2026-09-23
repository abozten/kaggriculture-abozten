# Submission 42 premium-sale tape analysis

## Baseline replay

I replayed current Sub42 in seat 0 against the recorded `mtmr_s1` action tape from episode 112014364 (the tape originally faced Sub40).

- Sub42 finished with **$85,943**; the tape finished with **$108,841**. Sub42 lost by **$22,898**.
- Sub42 sold **246 strawberries** and **188 milk**. The tape sold 81 strawberries and 121 milk. This repeats the historic excess premium-sale volume.
- Sub42 bought only **163 wheat**, versus Sub40's 6,548 in the original episode, so the wheat-pump error is corrected.
- Instrumented market fills show Sub42's average realized sale price was about **$60.80 per strawberry** and **$64.50 per milk**, compared with the original loss annotations of about $49 and $55. The premium sales still depress value, but this replay does not show the same per-unit price severity as the original.

## Fix experiments

I tried several changes against the same tape. All results below are Sub42 cash vs. tape cash; a wider negative gap means a worse result.

| Variant | Sub42 | Tape | Margin |
|---|---:|---:|---:|
| Current baseline | $85,943 | $108,841 | -$22,898 |
| Full marginal compiler instead of LITE mode | $85,368 | $107,607 | -$22,239 |
| Daily premium caps: 4 units/item | $35,869 | $125,500 | -$89,631 |
| Daily premium caps: 6 units/item | $68,199 | $148,089 | -$79,890 |
| Sell premium goods only after the four-turn town drain | $89,899 | $130,998 | -$41,099 |
| Trim within each order below 30% of base price | $93,024 | $129,726 | -$36,702 |

The marginal compiler had the smallest measured improvement, just **$659** on this one tape, but it still lost and changes the market policy broadly. The other interventions helped the tape opponent more than Sub42. **I did not keep any of these changes.** The checked-in Sub42 build remains the baseline.

## Next direction

The tape evidence points to production volume and route selection, rather than a simple market sell cap. Reducing sales lets the fixed tape opponent sell at better prices, so any durable correction likely needs to change what Sub42 produces or when it reaches the market. This is one open-loop tape and should be treated as a diagnostic, not a general win-rate estimate.

## Evidence

- Original replay: `../../../replays/episode-112014364-replay.json`
- Recorded opponent tape: `../../../kaggle_logs/_ltape_112014364/main.py`
- Current Sub42 market controller: `../src/kaggriculture/layers/sub40c.py`
