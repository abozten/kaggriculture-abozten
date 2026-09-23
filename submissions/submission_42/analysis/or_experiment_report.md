# Submission 42: route and market optimizer trial

The live agent was not changed. Experiments used `tools/or_experiment.py` and paired each variant with the saved Submission 42 baseline on the same opponent, seed, and seat. The baseline scores are in `seed_archetype_eval.json`; full variant scores are in `or_experiment.jsonl`. A positive delta means the variant improved our final cash margin over the opponent.

| Variant | Decision changed | Paired margin delta |
|---|---|---:|
| Route 9 → 101 | Day-6 yarn-board route, seed 5000, both seats vs Sub39 | -11,876, -11,976 |
| Route 9 → 101 | Same board, both seats vs V54 | -10,957, -10,957 |
| Route 9 → 3 | Same board, both seats vs Sub39 | -3,589, -3,392 |
| Marginal market compiler | Seeds 700, 900, 5000, both seats vs Sub39 | +213, +151, -498, -200, -2,689, -2,066 |
| Marginal market compiler | Seed 5000, both seats vs V54 | -1,989, -1,989 |

The route-101 intervention did not activate on seeds 700 and 900: the parent selected routes 107 and 105. On seed 5000 the first shops were `YARN_STORE` and `SMOOTHIE_SHOP`, and the parent selected route 9. Route 101 raised our own cash by about $16k against Sub39, but raised the opponent's cash by about $28k. This market effect made the win margin much worse. Route 3 also lost on this board.

The market variant enables Sub40C's existing exhaustive marginal sale-quantity search and deferred sales inside the compiler. The controller remains in lite mode, so farmer and hand actions are unchanged by this experiment. It helped on seed 700 and hurt on seeds 900 and 5000; the eight paired margins sum to -$9,067. None of the variant runs reported an MPC exception.

These trials do not support promoting either tested optimizer. The next useful route trial would score *compatible* route plans before the day-6 latch using live-opponent margin, including the opponent's price response. The next market trial should optimize the sale schedule across turns with an explicit terminal inventory penalty; simply deferring low-price units stranded value on the tested boards.
