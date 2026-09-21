# Submission 38

Submission 37 with a holdout-tested wheat-cycle capital policy:

- pump eligibility begins at step 144;
- volume target increases from `18 × wheat-demand shops` to `40 ×`, capped at 90;
- operating cash reserve decreases from $3,000 to $350;
- ten shed slots remain protected for physical deliveries;
- all route, crop, herd, sale-order, safety, and endgame logic is unchanged.

## Holdout benchmark

Seeds 1000–1019, both seats, 40 games per opponent:

- vs Submission 37: 35–5, mean margin +$496.1;
- vs V54: 37–3, mean margin +$514.7;
- vs Pipe16: 37–3, mean margin +$514.7;
- vs `other_people/ahmetberat`: 40–0, mean margin +$9,446.7.

The four-opponent unweighted mean margin is +$2,743.1. The strict +$1,000
per-opponent target was not reached against the near-mirror agents; failed
route-selection, early-melon, and longer-sale-horizon experiments were not
included in this package.
