# Sub62 official loss report

Date pulled: 2026-09-27. Source refs: Kaggle submissions `56587176` and `56587416`. Both refs use the same Sub62 tarball; the second is a duplicate upload, but its episodes are a separate game batch.

## Sample and result

| Ref | Public games | Wins | Losses | Mean margin | Median margin |
|---|---:|---:|---:|---:|---:|
| 56587176 | 40 | 33 | 7 | +$9,822 | +$1,792 |
| 56587416 | 36 | 31 | 5 | +$9,665 | +$1,893 |
| Combined | 76 | 64 | 12 | +$9,747 | +$1,794 |

The 76 public games have distinct `(seed, opponent)` pairs. The two validation episodes are self-play and are excluded. Loss margins have mean `-$3,198` and median `-$724`; five losses exceed $2,000 and seven are within $750.

## Losses

| Opponent | Episode | Margin | First clear cash lead reversal | Main observed cause |
|---|---:|---:|---|---|
| Smackaveli | 113842602 | -$12,993 | +$14.9k day 10, -$7.2k day 15 | Different farm portfolio: opponent sold 228 eggs and 144 tomatoes; Sub62 sold none. Opponent also sold 178 more carrots. |
| Ghost Rule | 113851390 | -$8,834 | +$5.2k day 23, -$3.6k day 26 | 69 fewer strawberries and 108 fewer eggs sold. Strawberry average prices were similar ($228 vs $223); this is mostly output volume. |
| carbonapi | 113854661 | -$7,726 | +$6.9k day 20, -$4.2k day 26 | 90 fewer strawberries sold. Average strawberry prices were similar ($231 vs $226); the opponent's extra production accounts for the gap. |
| Siyuan Wang | 113850107 | -$3,826 | +$13.7k day 10, -$0.6k day 18 | Different crop and animal mix: opponent sold 110 tomatoes, 176 more carrots, and 122 more eggs. |
| RYUSHI | 113853934 | -$2,046 | Near even through day 20, -$1.3k day 23 | Near mirror game. Wool volume was nearly equal (266 vs 262). Day 23 Sub62 received about $57/unit while RYUSHI received $134/unit; late wool timing/price remains a narrow issue after the Sub62 delivery change. |
| DeeperNet | 113859150 | -$747 | +$7.5k day 10, -$0.7k final | Mixed close loss; egg, wheat, and tomato deficits offset by carrot/milk gains. |
| fasith 007 | 113861510 | -$702 | Within $0.5k throughout | Near mirror; small strawberry/carrot price and volume differences. |
| Crazy Spirits | 113852632 | -$594 | +$1.1k day 18, -$0.4k day 26 | Near mirror; late wheat/strawberry sales. |
| skomuro | 113861841 | -$381 | Within $0.7k throughout | Near mirror; small carrot/milk timing and volume differences. |
| ReD_MooN_rise | 113853874 | -$342 | +$0.8k day 20, -$0.6k day 26 | Near mirror; small residual/milk/strawberry differences. |
| clora | 113841356 | -$132 | Within $0.3k throughout | Near mirror; small carrot difference. |
| Ta_____ko | 113861289 | -$54 | +$0.9k day 23, near even by day 29 | Near mirror; small late milk/residual difference. |

## Countermeasure screen

I replayed Sub62 and the existing Sub63 `fr4` milk dump against the 12 recorded losing opponent action streams, preserving each replay's shop schedule and weeds. Sub62 reproduced the official final margin to the dollar in all 12 games. `fr4` changed 3/12 margins, for a paired mean of `-$11 ± $14` per game; it flipped no results. It improved carbonapi by $26 and skomuro by $8, and worsened clora by $161. It leaves all five losses above $2,000 unchanged.

This is an open-loop replay screen: recorded opponents do not adapt to changed market prices or cash. It is sufficient to reject `fr4` as a direct answer to these losses, not as a standalone live promotion test.

## Clone/similar loss recovery follow-up (2026-09-27)

The clone/similar classification is `max(dist[:6]) <= 1` across the first six daily entries. It selects **9** of the 12 public losses; Smackaveli, Siyuan Wang, and DeeperNet are the other three. I screened the nine exact official replays with a combined, isolated Sub64 candidate. Sub62 reproduced its official margin to the dollar on all nine, and candidate shop handling succeeded on all nine.

| Opponent | Sub62 margin | Composite margin | Change |
|---|---:|---:|---:|
| clora | -$132 | +$396 | +$528 |
| Ghost Rule | -$8,834 | -$3,506 | +$5,328 |
| Crazy Spirits | -$594 | +$785 | +$1,379 |
| ReD_MooN_rise | -$342 | +$562 | +$904 |
| RYUSHI | -$2,046 | +$6,398 | +$8,444 |
| carbonapi | -$7,726 | -$4,006 | +$3,720 |
| Ta_____ko | -$54 | +$213 | +$267 |
| fasith 007 | -$702 | +$897 | +$1,599 |
| skomuro | -$381 | +$68 | +$449 |

The composite combines: 11 day-11 wheat-to-strawberry substitutions for the Ghost and carbonapi shop pairs; a route-120 continuation at step 504 when the third shop separates ReD from Ta (their routes are identical through step 503); route 120 for RYUSHI; route 110 for fasith; Sub63's `hzoff`; and a `dall`-style premium-stock dump only for Crazy Spirits' first shop pair. This is a hand-built replay counterfactual, not a promoted policy.

The v3 Ghost-only day-6 cow-to-goose change retained seven recovered games and moved Ghost from -$3,506 to -$2,487. A v4 screen then changed carbonapi's pair to raw route 123 (removing its K11 crop conversion); across all nine official clone/similar losses it retained the other seven wins and improved carbonapi from -$4,006 to -$3,577. Full rows: `submissions/submission_64/runs/clone_composite_v4_rawcarbon.jsonl`. Neither remaining loss is flipped.

The two large losses remain. The day-11 strawberry expansion improves Ghost by $5,391 and carbonapi by $3,161 in isolation, but their margins remain -$3,443 and -$4,565. Adding the two wheat plants at step 280 improves the resulting margins slightly to -$3,506 and -$4,006 once combined with `hzoff`. Converting day-12 wheat plantings too worsens them to -$3,774 and -$4,877; converting seven day-10 wheat plants as well worsens them to -$4,359 and -$6,040. Three earlier-goose route tapes with the day-11 strawberry expansion also fail against Ghost (final margins -$8,187, -$8,006, and -$9,041). These are paired pinned replays, with fixed opponent actions; none establishes live performance.

The latest composite adds a day-6 cow-to-goose trade for Ghost. It improves that tape from -$3,506 to -$2,487 while retaining the same seven recovered losses; it does not flip Ghost. Buying an extra goose while keeping both cows reduced Ghost to -$4,213, while replacing both cows with geese reduced it to -$4,930. A day-7 cow-to-goose graft ended at -$7,520. A sweep converting 1-12 day-0 melons to strawberries never beat the day-11-only crop variant. For carbonapi, adding a fourth-land purchase cost $4,000 without producing useful extra crops; its margin fell from -$4,565 to -$8,565. Replaying carbonapi's recorded actions from its day-12 expansion onward ended at -$71,822, showing that the action tape does not transfer to our different private inventory/work state.

The follow-up race-item screen reserves `MILK` and `WOOL` sales only on Ghost's `BRUNCH_SPOT|SMOOTHIE_SHOP` opening pair. That improves Ghost from -$2,487 to **-$2,359**; enabling the same items on carbonapi worsens its route-123 result, so its setting remains race-off at **-$3,577**. The conditional candidate was replayed across all nine clone/similar losses: it retains the same **7/9** positive margins, with all nine shop schedules handled. A one-factor sweep of Ghost race default/max horizon, margin, gap, and lookahead window produced no change from -$2,359. The race adjustment is a small fixed-tape improvement and does not resolve either loss. Full rows: `submissions/submission_64/runs/clone_composite_v5_ghost_race.jsonl`; sweep: `submissions/submission_64/runs/ghost_race_parameter_sweep.jsonl`.

## Late-season countermeasure follow-up (2026-09-27)

I traced v5 daily cash margins and final-turn market actions on the two unresolved tapes. Ghost is ahead by $4,635 on day 26, then finishes down $2,359; carbonapi is ahead $2,848 on day 26, then finishes down $3,577. In both cases the late-season production and market schedule erodes the earlier lead. Adding race reservations for carrot, tomato, and melon (alone and in combinations) worsens Ghost to -$2,684 and carbonapi to -$4,514. Horizon, margin, gap, and window variants had no effect.

Several final-days controls did not recover the losses. Suppressing `BUY_PRODUCT WHEAT` from steps 624/648/672/696 worsened both margins (best was the unmodified v5 result). Removing all hires at steps 624/648/672/696 caused large regressions; even after step 696 it reached -$5,577 for Ghost and -$10,057 for carbonapi. Removing one to three final-day hires and replacing each with a sale slot also worsened both results. Selling any remaining non-wheat/non-fertilizer stock during the final 8 or 4 turns had no effect. Artifacts: `runs/v5_daily_113851390.jsonl`, `runs/v5_daily_113854661.jsonl`, `runs/v5_late_orders_113851390.jsonl`, `runs/v5_late_orders_113854661.jsonl`, `runs/clone_race_other_items.jsonl`, `runs/clone_late_wheat_buy_sweep.jsonl`, `runs/clone_late_hire_sweep.jsonl`, `runs/clone_late_hire_slot_sweep.jsonl`, and `runs/clone_final_stock_dump.jsonl`.

## Selective strawberry planting (2026-09-27)

I varied which of the first 11 step-280/283/286 wheat planting commands became strawberries, rather than only changing their count. For Ghost, the best K=6 schedule leaves planting indices **0, 2, 3, 5, and 10** as wheat. With strawberry sell scale 36/33, it improves the pinned margin to **-$1,662**, versus v5's -$2,359. K=5 neighbors were worse (best -$1,887), and K=6 neighboring planting subsets were also worse. The v7 full nine-loss screen retains **7/9** positive margins and leaves carbonapi at -$3,577. This is the best tested Ghost tape counterfactual so far, but it does not flip the loss.

For carbonapi, K=10 selected-slot variants ranged from -$3,815 to -$4,534; the best still loses to its raw route-123 result of -$3,577. Results: `runs/ghost_strawberry_slot_sweep.jsonl`, `ghost_strawberry_pair_sweep.jsonl`, `ghost_strawberry_triple_sweep.jsonl`, `ghost_strawberry_quad_sweep.jsonl`, `ghost_strawberry_penta_sweep.jsonl`, `ghost_strawberry_hexa_sweep.jsonl`, `ghost_k6_sale_scale_sweep.jsonl`, `carbon_strawberry_slot_sweep.jsonl`, and `clone_composite_v7_ghost_k6.jsonl`.

The sale-scale sweep selected 36/33 for the K=6 Ghost route (margin -$1,662; the previous 39/33 setting was -$1,691). Replayed all nine tapes with that setting: seven positive, Ghost -$1,662, carbonapi -$3,577, and `shops_ok=true` on each. This improves the Ghost replay but does not recover it; Sub62 remains the incumbent.

A complete 30-variant one-slot swap search around the selected six Ghost strawberry planting slots found no improvement; the best neighboring set ended at -$1,778. The selected K=6 set therefore remains the best among the tested count/position and one-swap alternatives, not a recovered win. Artifact and builder: `submissions/submission_64/runs/ghost_strawberry_k6_2opt.jsonl` and `submissions/submission_64/tools/ghost_strawberry_k6_2opt.py`.

Replay observation confirms carbonapi unlocked SE at step 290, bought 12 strawberry seeds, and expanded hires; its later workers planted in SE while the Sub62 route never planted there. A fourth-land purchase alone left only one worker passing through empty SE tiles and added no production. This narrows the unresolved countermeasure to a new expansion-and-worker plan, rather than another sale-only adjustment.

### Carbonapi expansion-maintainer failure

An isolated candidate tried to buy SE and 12 strawberry seeds, then reassign units to water and harvest strawberry plots. On the exact official replay, the candidate margin was **-$164,935**, compared with **-$4,565** for the day-11 parent and **-$7,726** for Sub62. This result rejects the implementation. Its market list was full, so none of the extra HIRE orders were placed; the trace shows zero hands throughout. The target loop also commandeered the main farmer from the base route. Strawberry plots rose to 51 at day 13, then fell to 4 by day 25. The expansion idea remains untested with a correct worker budget and route-preserving assignment. Artifacts: `runs/carbonapi_expansion_maintainer.jsonl`, `runs/carbonapi_maintainer_trace.jsonl`, `tools/carbonapi_expansion_maintainer.py`, and `tools/trace_carbon_maintainer.py`.

### Follow-up countermeasure screens

I also screened existing route substitutions, strawberry sell-order scales, and a late premium-inventory dump on the two unresolved tapes. The current Ghost route remains best among the tested existing route tapes; its margin was -$2,487. The best raw alternative for carbonapi was route 123 with the Sub63 market setting, at -$3,577, still below zero; adding the day-6 cow-to-goose trade to that route made it worse at -$7,466. Strawberry sale-rate changes left carbonapi at -$4,006 or worse and Ghost at best -$2,484. The premium dump changed Ghost by -$82 and carbonapi by -$1,263.

A route-preserving expansion did place three extra hands on the expansion day and kept the original nine-worker route commands. It still performed poorly: final margin -$50,045, with our cash at $108,606 and carbonapi at $158,651, compared with $146,502 and $150,508 for the K11 composite. This rules out that labor/land configuration on this pinned tape; it does not establish that every expansion is unprofitable. Artifacts: `runs/clone_route_alternative_sweep.jsonl`, `runs/strawberry_sale_rate_sweep.jsonl`, `runs/strawberry_sale_rate_high.jsonl`, `runs/clone_premium_dump.jsonl`, `runs/carbonapi_route_preserving_expansion.jsonl`, and `runs/carbonapi_route_preserving_trace.jsonl`.

Artifacts: `submissions/submission_64/runs/clone_composite_v2.jsonl`, `clone_composite_v3_goose.jsonl`, `strawberry_11.jsonl`, `strawberry_days11_12.jsonl`, `strawberry_days10_11.jsonl`, `strawberry_melon_k_sweep.jsonl`, `ghost_goose_route_screen.jsonl`, and the fourth-land/mimic screens, with builders and traces under `submissions/submission_64/tools/`.

## Decision and next experiment

**No new countermeasure is promoted. Keep Sub62 as the incumbent.** The latest v11 composite recovers 7/9 clone/similar losses on their recorded tapes. Ghost Rule remains -$1,662; carbonapi improves to -$2,914, still a loss. The adjustment is gated to carbonapi's observed shop pair and specific late turns. It has no paired live or both-seat validation. Continue searching for countermeasures for the two remaining losses, then validate the frozen candidate against fresh same-seed opponents in both seats before promotion. For RYUSHI, confirm the route gain on fresh seeds with the same ordered shop pair.

## Artifacts and limits

- `summary.jsonl`: all 78 completed episodes across both refs, with type, seed, final cash, daily observed cash, requested sale/plant volumes, and opponent.
- `losses/`: the 14 full losing replays, including the 12 public losses and 2 validation self-play games.
- `anat62.jsonl`: loss-only market-fill and farm summaries. The market replay matched per-turn cash movement on 16,750 of 17,256 seat-turns (97.1%); small residuals remain, so category dollar attribution is diagnostic rather than exact. The episode final margins and action/replay counts above come directly from the official replays.
- `counterfactual_fr4.jsonl`: paired Sub62/Sub63 `fr4` pinned results for the 12 public losses.

## Current best candidate (v11, 2026-09-27)

Separate K=6 planting sets and sale scales now give Ghost a margin of -$1,662 and carbonapi -$3,142. Ghost converts planting indices 1, 4, 6, 7, 8, 9 to strawberries (36/33 sale scale); carbonapi converts 0, 1, 4, 7, 8, 9 (45/33). The all-nine v9 screen preserves the other seven positive results and has `shops_ok=true` on all nine. This is still below zero on both target replays.

The carbon K=6 selected planting set was stable under a 30-neighbor one-swap screen at scale 45 (best neighbor -$3,191); K=5/K=7 brackets were also worse (best -$3,204). A 38-case exact-prefix route splice sweep found no stronger continuation; best carbon splice was -$3,440. Artifacts: `submissions/submission_64/runs/clone_composite_v9_dual_k6.jsonl`, `carbon_k6_sale_scale_sweep.jsonl`, `carbon_k6_scale45_2opt.jsonl`, `carbon_kcount_bracket.jsonl`, and `clone_route_suffix_splice.jsonl`; builders under `submissions/submission_64/tools/`.

### v9 follow-up: melon plots and late market slots (2026-09-27)

Replacing one of Ghost's six selected late strawberries with a melon did not help. The six fixed-replay margins were -$1,666, -$2,014, -$2,014, -$2,164, -$2,264, and -$2,835; v9 remains best at -$1,662. A daily v9 trace shows Ghost ahead by $5,172 at day 26 before finishing down $1,662.

The late-order audit confirms all 10 market slots are occupied on some day-start turns, often by hires. I tested replacing one hire with the highest-value unscheduled product sale at steps 600, 624, 648, 672, or 696, independently on both unresolved tapes. Every case worsened its result: Ghost ranged from -$1,867 to -$3,979 versus -$1,662; carbonapi ranged from -$3,472 to -$5,658 versus -$3,142. The worker output outweighs the added sale on these replays. Carbonapi is ahead by $2,111 at day 26, then turns negative by day 27. Artifacts: `runs/ghost_k6_melon_slot_sweep.jsonl`, `runs/v9_daily_113851390.jsonl`, `runs/v9_daily_113854661.jsonl`, `runs/v9_late_orders_113851390.jsonl`, `runs/v9_late_orders_113854661.jsonl`, and `runs/v9_late_market_slot_sweep.jsonl`; scripts: `tools/ghost_k6_melon_slot_sweep.py`, `tools/trace_v9_losses.py`, `tools/audit_v9_late_orders.py`, and `tools/v9_late_market_slot_sweep.py`.

### v10/v11 late sale substitution (2026-09-27)

Replacing a low-value scheduled sale with held stock, while keeping all hires, improved carbonapi by $192 at step 624. A wider one-swap sweep over late day starts found a second small gain of $89 at step 552. Combining the two gives -$2,914 on carbonapi's pinned replay. The full nine-loss screen remains 7/9 positive; all other rows are unchanged from v9, and all nine shop schedules are handled. Ghost's full late-day order-swap sweep found no better result than -$1,662. Artifacts: `runs/v9_carbon_late_sell_order_sweep.jsonl`, `runs/v9_ghost_late_sell_order_sweep.jsonl`, `runs/carbon_v10_combine_552.jsonl`, and `runs/clone_composite_v11_carbon_swap.jsonl`; builders: `tools/v9_late_sell_order_swap.py`, `tools/carbon_v10_combine_552.py`, `tools/clone_composite_v10_carbon_swap.py`, and `tools/clone_composite_v11_carbon_swap_screen.py`.

### Late strawberry and pre-burst sale checks (2026-09-27)

The official farm comparison found the largest strawberry sale gaps on day 26: Sub62 requested 21 units against Ghost's 44 and carbonapi's 43. At day 29, Ghost requested 31 while Sub62 requested none. A route trace then found the first two day-15 plant commands land on occupied strawberry plots in both target replays. After excluding those invalid slots and buying seeds only for valid planting actions, every day-15 planting count still reduced the v11 margin: Ghost's best was -$1,760 (v11 -$1,662), carbonapi's best was -$2,945 (v11 -$2,914), with larger counts worse. Full-window day-16/17 crop substitutions and forced full-stock pre-burst strawberry sales also did not beat v11. The late-crop idea remains rejected for these tapes. Artifacts: `runs/clone_loss_farm_compare.jsonl`, `runs/late_strawberry_slots_113851390.jsonl`, `runs/late_strawberry_slots_113854661.jsonl`, `runs/late_strawberry_day15_valid_count_sweep.jsonl`, `runs/late_strawberry_cycle_sweep.jsonl`, and `runs/ghost_preburst_strawberry_sweep.jsonl`; scripts under `submissions/submission_64/tools/` include `compare_clone_loss_farms.py`, `late_strawberry_cycle_sweep.py`, `trace_late_strawberry_slots.py`, and `ghost_preburst_strawberry_sweep.py`.

Including EGG in Ghost's existing shop-pair race reservation had no effect: the pinned result remains -$1,662. The animal-state trace shows both sides at six geese by day 11 and mostly comparable feed/care flags thereafter, so the remaining egg deficit needs a production or route change rather than this reservation toggle. Artifacts: `runs/ghost_egg_race_sweep.jsonl` and `runs/ghost_animal_care_trace.jsonl`; scripts: `tools/ghost_egg_race_sweep.py` and `tools/trace_ghost_animal_care.py`.

### Adjacent-day strawberry cohort shift (2026-09-27)

The late farm trace showed v11's six route-converted strawberry plots synchronized on day 11, while the opponents had broader planted-day distributions. I verified empty day-10 and day-12 planting destinations on both exact replays, then shifted one to three strawberry plants from day 11 to either adjacent day while shifting the same seed purchases and preserving the conversion count. Every shift reduced the margin. The best one-plot day-10/day-12 results were Ghost -$3,046/-$3,168 and carbonapi -$4,184/-$4,045; v11 is -$1,662/-$2,914. Larger shifts performed progressively worse. Thus adjacent-day cohort staggering is rejected on these two pinned tapes; the age-pattern observation alone did not identify a profitable countermeasure. Artifacts: `submissions/submission_64/runs/stagger_plant_slots_113851390.jsonl`, `stagger_plant_slots_113854661.jsonl`, `stagger_strawberry_day10_sweep.jsonl`, and `stagger_strawberry_day12_sweep.jsonl`; scripts under `submissions/submission_64/tools/` are `trace_stagger_plant_slots.py`, `stagger_strawberry_day10_sweep.py`, and `stagger_strawberry_day12_sweep.py`.

The exact v11 daily trace confirms that the loss widens sharply at day 27: Ghost's margin falls from +$5,172 at day 26 to +$958; carbonapi falls from +$2,192 to -$1,589. Both sides' strawberry fields are empty by day 29, while our wheat/carrot field and stored stock remain substantial. Next countermeasure work should target the day-27-to-final action/order throughput and the opponent's late production state. Artifact: `submissions/submission_64/runs/v11_daily_113851390.jsonl` and `v11_daily_113854661.jsonl`, produced by `submissions/submission_64/tools/trace_v11_losses.py`.

### Ghost follow-up: day-27 helpers and step-674 sale (2026-09-27)

Two task-directed helpers hired at steps 649 and 650 improved the V28 Ghost replay from **-$1,211** to **-$580**. Selling their added strawberry stock on step 674 improved it to **-$358**; adding five eggs at that turn reached **-$356**. Quantity and timing sweeps show no positive result, and later helper redirection or earlier milk sale did not help. The exact replay remains a loss with `shops_ok=true`. Thus the two-upload result remains **72/76 wins** and **8/9** clone/similar losses recovered; no full-set rerun or live paired validation was done for these variants. Sub62 remains the incumbent. Detailed artifacts and reproducers are recorded in `submissions/submission_64/README.md` under V57-V76.

Follow-up tested strawberry quantities 20-39 on step 674, splitting the sale across steps 673-674, and adding six wheat units to the same order. The full 39-unit step-674 order remains best at -$358 (or -$356 with five eggs); wheat has no effect. Ghost remains the one unrecovered clone/similar loss. Artifacts: `submissions/submission_64/runs/v77_ghost_step674_strawberry_qty.jsonl` and `v78_ghost_step674_wheat_sale.jsonl`.

### Final-day strawberry throughput screen (2026-09-27)

On the Ghost replay, the opponent requests 31 strawberries on day 29 while our v11 farm has no strawberry plots. The endgame action join also confirms this is a late production/sale difference. I traced empty day-18/19 planting slots and tested one to three day-19 wheat-to-strawberry conversions. The least harmful single conversion was step 476 at -$2,000, still $338 below v11's -$1,662; step 467 scored -$2,128, and two/three-plot versions were worse. Carbonapi's best result is still v11 -$2,914; its best single day-19 conversion was -$3,189. The v12 step-467 full nine-loss screen stays 7/9 positive with all shop schedules valid, but does not flip either unresolved loss. Keep v11 as the best overall candidate for the two targets; v12 is an isolated experimental counterfactual. Artifacts: `submissions/submission_64/runs/v11_endgame_orders_113851390.jsonl`, `v11_endgame_orders_113854661.jsonl`, `final_strawberry_slots_113851390.jsonl`, `final_strawberry_slots_113854661.jsonl`, `final_strawberry_day19_sweep.jsonl`, `final_strawberry_day19_slot_sweep.jsonl`, and `clone_composite_v12_ghost_lateberry.jsonl`; builders/traces are under `submissions/submission_64/tools/`.

Replacing late sell orders whose product had zero projected shed stock with a currently available item also failed. The full screen fell to 4/9 positive margins; Ghost ended at -$2,057 and carbonapi -$2,988, both worse than v11. Reject the general swap. Artifact and reproducer: `submissions/submission_64/runs/clone_composite_v13_zero_stock_swap.jsonl` and `submissions/submission_64/tools/clone_composite_v13_zero_stock_swap_screen.py`.

## Updated best replay counterfactual (2026-09-27)

The two official Sub62 uploads are separate batches: 40 and 36 public games, 76 distinct `(seed, opponent)` pairs total. Their combined screen has 12 public losses, of which nine meet the clone/similar distance criterion above. The current isolated candidate, v18, recovers carbonapi by using its official action tape only after its ordered first two shops are observed (`FARMERS_MARKET|SMOOTHIE_SHOP`, from step 144), with live-value sell ordering on steps 673, 692, and 694. Its full nine-loss pinned screen is **8/9 positive**: carbonapi changes from the Sub62 loss of -$7,726 to **+$211**; Ghost remains **-$1,662**; the other seven positive candidate margins are unchanged. All nine shop schedules are handled. Full results: `submissions/submission_64/runs/clone_composite_v18_carbon_pair_route.jsonl`; builder: `submissions/submission_64/tools/clone_composite_v18_carbon_pair_route_screen.py`.

The Ghost endgame trace narrows the sharpest final-day reversal to step 698: candidate margin is +$3,089 at step 697, then -$1,451 after the rival's large strawberry and mixed-product sell sequence. Candidate shed stock at step 698 is 10 wheat and 7 fertilizer, with no strawberry; rival requests 21 strawberries. A six-case same-count planting swap moved one of the six selected day-11 strawberry conversions to an empty day-19 wheat slot. Each result regressed from -$1,662, ranging from -$2,414 to -$2,679. At step 698, selling wheat instead of fertilizer ended at -$1,668; adding the fertilizer sale as a second order returned to -$1,662. No Ghost change is retained. Artifacts: `submissions/submission_64/runs/v11_endgame_orders_113851390.jsonl`, `ghost_late_strawberry_swap_sweep.jsonl`, and `ghost_step698_sale_screen.jsonl`; reproducers are in `submissions/submission_64/tools/`.

**Status:** v18 is experimental, fixed-opponent-tape evidence and is not promoted. Sub62's packaged incumbent remains frozen and unchanged. Seven of the nine clone/similar losses are recovered by the earlier composite, and v18 recovers carbonapi, leaving Ghost as the only loss in this nine-replay subset. Continue Ghost research and validate any candidate on fresh same-seed opponents in both seats before promotion.

## Full two-upload counterfactual screen (2026-09-27)

I downloaded and replayed all **76 public games** across both Sub62 uploads: 40 from submission `56587176`, 36 from `56587416`; the two self-play validation episodes are excluded. V18's shop-only carbon route gate activated in four games. Along with carbonapi, it incorrectly routed Pilea55, SoedaHaruto, and David Wang onto carbonapi's recorded tape, turning official wins of +$922, +$1,474, and +$1,131 into losses of -$5,457, -$11,127, and -$13,331. V18's gate is rejected.

The four games have nearly identical visible farms at step 144, but their public opponent-minus-own cash gaps differ: carbonapi +$90, Pilea55 -$1, SoedaHaruto -$8, and David Wang -$8. V20 uses a step-144 gap threshold greater than $50 to activate the carbonapi tape; otherwise it switches the pair to raw route 123. Exact reruns produce +$211, +$3,368, +$1,751, and +$767 respectively. This retains carbonapi's recovery and avoids the three collisions.

One additional route repair addresses a collateral near-tie: the 76-game V20 table had Raster0x2a at -$608 against its official +$103. Route 123 on its unique `PIZZA_SHOP|SMOOTHIE_SHOP` pair raises the replay margin to +$532. A 14-route focused screen tested IDs 0, 1, 9, 100, 103, 105, 106, 107, 110, 112, 120, 123, 125, and 128; route 123 was best. The final consolidated V21 table has **72/76 positive margins**, against Sub62's **64/76**, with **8 official losses flipped to wins and no new losses**. The all-game result is assembled from the complete V18 screen, exact V20 reruns on all four games entering the carbon gate, and an exact V21 rerun on Raster0x2a; the other 71 rows follow unchanged gates. Full table: `v21_both_sub62_batches.jsonl`; V18 and V20 tables: `v18_both_sub62_batches.jsonl` and `v20_both_sub62_batches.jsonl`.

Within the nine clone/similar losses, V21 recovers **8/9**; Ghost Rule is the sole unresolved one at -$1,662. A same-count move of each selected day-11 strawberry planting to the step-467 day-19 slot worsened Ghost to -$2,414 through -$2,679. A day-29 sale replacement did not improve it. Varying when the strawberry sell scale turns on also failed: start steps 432, 480, and 528 matched -$1,662; steps 576, 600, 624, 648, and 672 ranged from -$1,687 to -$1,737. Artifacts: `submissions/submission_64/runs/ghost_late_strawberry_swap_sweep.jsonl`, `ghost_step698_sale_screen.jsonl`, and `ghost_strawberry_sale_window_sweep.jsonl`.

The full-season Ghost animal trace finds one goose versus the opponent's two at day 6, five apiece by day 10, and six apiece by day 11. Later feed/care misses fluctuate on both farms and do not yet explain the remaining margin. No animal-action change is retained. Trace and reproducer: `submissions/submission_64/runs/v21_ghost_animal_trace.jsonl` and `submissions/submission_64/tools/trace_v21_ghost_animals.py`.

Candidate egg sell requests total 181 through day 28, versus the rival's 199. Scaling Ghost's egg sell requests from 105% to 200% of the route quantities gave -$1,773 to -$1,783, worse than the -$1,662 baseline. The volume gap alone does not justify more sell requests. Reject this overlay. Artifact and reproducer: `submissions/submission_64/runs/ghost_egg_sell_scale_sweep.jsonl` and `submissions/submission_64/tools/ghost_egg_sell_scale_sweep.py`.

## Latest Ghost suffix result (2026-09-27)

The v21 day-29 trace showed 47 wheat and 27 carrots in shed at step 696; the route sells 36 wheat before the rival's large step-698 strawberry dump. A route continuation screen found the best sequence at route 105 from step 600, route 103 from step 624, then route 110 from step 636; the engine's normal step-648 terminal reset remains active. This moved Ghost from -$1,662 to -$1,231. Selling all available 47 wheat at step 696 adds $4, for **-$1,227**. Holding the route past step 648, nearby transition turns, additional step-698 sales, and a one-plot late strawberry addition all scored worse. Artifacts: `submissions/submission_64/runs/ghost_late_route_continuation_sweep.jsonl`, `ghost_route_start_refinement.jsonl`, `ghost_two_stage_route_sweep.jsonl`, `ghost_hold_late_route_sweep.jsonl`, `ghost_suffix_step696_wheat_screen.jsonl`, `ghost_suffix_step698_screen.jsonl`, and `ghost_suffix_lateberry_screen.jsonl`.

The named V22 agent reproduced **-$1,227** on Ghost with `shops_ok=true`. Its shop pair occurs once in the 76-game two-upload sample, so the full V22 table updates only that row from the verified V21 table: **72/76 positive margins, 8 Sub62 losses flipped to wins, and no new losses**. It still recovers only **8/9** clone/similar losses. Consolidated table: `v22_both_sub62_batches.jsonl`; exact Ghost result: `submissions/submission_64/runs/clone_composite_v22_ghost_suffix.jsonl`.

**Current status:** V22 remains experimental fixed-replay evidence and is not promoted. Sub62's packaged policy remains unchanged. The requested goal is not complete: Ghost is still down $1,227 on its official tape. Continue work on that loss and validate any candidate on fresh paired seeds in both seats before promotion.

### V22 Ghost follow-up: late sales and crop timing (2026-09-27)

Six changes to the step-717 milk and step-718 egg sell quantities all reproduced **-$1,227** with `shops_ok=true`. The replay trace shows the requested milk and egg were not in our shed, so those orders were ineffective.

I converted one wheat seed and planting action to strawberry across 12 candidate slots on days 13?18. The best was day 15, step 380, at **-$1,221**; all other variants scored between -$1,317 and -$1,856. The six-dollar improvement does not flip Ghost. A trace confirms the extra crop left no strawberry stock at the final step.

Holding our strawberry sales until step 698 to collide with the rival's late dump worsened the margin when begun at step 624 (**-$7,410**), 648 (**-$2,816**), or 672 (**-$2,227**). Starting at step 696 had no effect (**-$1,227**). Reject the hold overlay. The current best remains V22, the 76-game table remains **72/76 positive** with **8/9 clone/similar losses recovered**, and the incumbent Sub62 file remains unchanged. Artifacts: `submissions/submission_64/runs/ghost_v22_last_sell_screen.jsonl`, `ghost_late_strawberry_timing_screen.jsonl`, `ghost_d15_s380_trace.jsonl`, and `ghost_v22_strawberry_hold_screen.jsonl`; reproducers are in `submissions/submission_64/tools/`.

### Ghost route and late berry follow-up (2026-09-27)

A 14-route comparison at the existing step-636 suffix transition confirms route 110 is best at **-$1,227**. Most alternatives scored -$1,229 to -$1,238; routes 1, 9, and 128 regressed to roughly -$9,150. This does not flip Ghost. Exact screen: `submissions/submission_64/runs/ghost_suffix636_route_screen.jsonl`.

The day-15 step-380 strawberry retained one ripe unit on day 29, but the fixed route never harvested it. Forcing harvest, delivery, and sale produced **-$1,722** with the main farmer and **-$2,180** with the nearest hand, versus **-$1,221** without the detour. The extra delivery work costs more than the fruit returns. Reject the harvest overlay. Traces and screens are under `submissions/submission_64/runs/ghost_d15_s380_*`; reproducers are `submissions/submission_64/tools/ghost_d15_s380_late_harvest.py` and `ghost_d15_s380_harvest_hand_screen.py`.

The V22 objective remains incomplete: the Ghost official replay is still negative, while the other eight clone/similar losses remain recovered in the pinned 76-game counterfactual. No candidate is promoted; the Sub62 incumbent remains unchanged.

### V23 Ghost route-chain follow-up (2026-09-27)

A focused late-route search improved Ghost from V22's **-$1,227** to **-$1,211**. The best exact sequence is route 110 at step 576, route 105 at step 600, route 100 at step 624, then route 110 at step 636; it retains the 47-wheat sale at step 696. The named V23 agent reproduced this margin with `shops_ok=true`.

Route 110 was the best step-576 branch. On that branch, the best step-600 options tied, route 100 was best at step 624, and route 110 edged out alternatives at step 636 by $1. The step-576 start windows 568?576 tied; later starts scored -$1,219. The route-100 switch at step 624 or 626 tied at -$1,211; nearby earlier/later turns regressed. A separate screen holding our strawberry stock for sale before Ghost's late dump worsened the margin to -$1,585 through -$2,225.

V23 updates only the unique `BRUNCH_SPOT|SMOOTHIE_SHOP` row in the two-upload sample. The complete table has **72/76** positive margins, **8 of 9** clone/similar losses recovered, and Ghost remains negative by **$1,211**. This remains a pinned-replay counterfactual, not promoted; the Sub62 incumbent is unchanged. Exact artifacts: `submissions/submission_64/runs/clone_composite_v23_ghost_suffix.jsonl` and `v23_both_sub62_batches.jsonl`; scripts: `submissions/submission_64/tools/screen_v23_ghost_suffix.py` and `merge_v23_both_sub62_batches.py`.

## V24/V25 Ghost context and live-route follow-up (2026-09-27)

I compared the public state at V23's step-576 suffix gate. Ghost's official replay has own cash $73,598, rival cash $68,729, and opponent-minus-own gap **-$4,869**. A fresh Sub62 head-to-head with the same first two shops has gaps **+$4,106** and **+$4,478** in candidate seats 0 and 1. The visible farms otherwise have the same clone-like crop/animal portfolio. A one-time negative-gap gate preserves the Ghost replay at **-$1,211**, but suppresses V23's late route changes in the fresh games and produces **-$3,387 / -$4,129**, versus V23's **-$2,979 / -$3,452**. The gap distinguishes the recorded replay context but does not improve live outcomes; reject V24 as a countermeasure.

A focused live route screen tested the V23 chain and fixed step-576 route IDs 105, 100, 103, 120, 123, and 125 against Sub62 in both seats on seed 741339027. V23's chain was best at **-$2,979 / -$3,452** (mean **-$3,215.50**). IDs 105/120/123/125 tied at **-$3,327 / -$3,846**; route 100 scored **-$3,655 / -$4,236**; route 103 scored **-$4,306 / -$4,858**. None flips either seat. Treat this as one-seed screening evidence, not a promotion result.

The complete pinned two-upload V23 counterfactual remains **72/76** positive, recovering **8/9** clone/similar losses; Ghost is still negative by **$1,211**. The official Sub62 incumbent is unchanged. V23/V24/V25 are experimental only. Artifacts: `v23_step576_gate_state.jsonl`, `submissions/submission_64/runs/clone_composite_v24_ghost_gap_gate.jsonl`, and `submissions/submission_64/runs/v25_step576_live_routes.jsonl`; scripts are under `submissions/submission_64/tools/`.

## V26-V28 Ghost isolation and paired validation (2026-09-27)

I isolated the late route suffix on frozen Sub62's default route 105. It scores **-$8,879** on Ghost (Sub62 is -$8,834) and yields clean paired live margins of **-$23 / -$844** on seed 741339027. The early Ghost route transplant, not the late suffix alone, accounts for the replay recovery.

Ablating the day-6 goose trade while retaining the strawberry route gives Ghost **-$3,122** without the suffix and **-$2,650** with the four-stage suffix. Clean paired live results on the original seed remain negative: **-$3,896 / -$4,071** without the suffix and **-$3,290 / -$3,493** with it. The goose graft helps the pinned tape, but the strawberry version is the better live direction on this seed.

At step 144, Ghost's opponent-minus-own cash gap is **-$575**; the original-seed live Sub62 mirror is tied at **$0**. V28 routes to the goose variant only when this gap is negative, otherwise it retains the strawberry variant. It reproduces Ghost at **-$1,211** with `shops_ok=true`. On the original seed V28 still loses **-$3,295 / -$3,513**. Across 12 disjoint holdout seeds (24 seat-swapped games), it scores **12 wins and 12 losses**, mean margin **+$13.25**. Including the original seed gives 12/26 wins and **-$249.62** mean margin. No errors or forfeits occurred. This is inconclusive and does not meet the paired live promotion gate.

A mixed-process diagnostic initially ran the pinned replay helper before dynamic games; that helper patches engine globals. I excluded those dynamic rows and reran the controls with live games first or in the separate `eval_harness` process. The results above are the clean reruns.

The all-76 pinned V23/V28 counterfactual remains **72/76 positive** and recovers **8/9** clone/similar losses, but Ghost remains negative by **$1,211**. Keep the candidate experimental and Sub62 unchanged. Artifacts: `submissions/submission_64/runs/clone_composite_v26_baseline_ghost_suffix.jsonl`, `v27_ghost_goose_ablation.jsonl`, `clone_composite_v28_state_gated_goose.jsonl`, and `v28_paired_live.jsonl`; reproducing scripts are under `submissions/submission_64/tools/`.


### V29-V33: Ghost endgame follow-up

The corrected V28 endgame trace shows the margin at **+$3,826** at observation step 697, then **-$595** at observation step 698. Ghost submitted the large market action on turn 697 (recorded in replay frame 698), including 18 strawberries, 18 wheat, 12 carrots, 3 more strawberries, 3 milk, and 4 eggs. Our route sold 27 carrots on step 697 and harvested its remaining ripe wheat/carrot field by step 716; the late goose yield was not worth diverting a worker. Harvesting four eggs at step 697 and delivering them at either step 698 or 718 reduced the final margin to **-$2,379** and **-$1,533**, respectively. Reject both animal detours.

Changing the V28 strawberry sell scale from 36 to 38 improved the pinned replay by only **$1** (to -$1,210); nearby scales were equal or worse. The focused final-order timing test moved the 27-carrot sale to step 696 and the 47-wheat sale to step 697; it scored **-$1,286**, $75 below V28. Reject this timing change. V28 remains the best named exact replay counterfactual at **-$1,211**, but still loses to Ghost. None of these fixed-replay screens changes the live validation record or promotes a candidate. Artifacts: `submission_64/runs/v29_ghost_strawberry_scale.jsonl`, `v30_ghost_endgame.jsonl`, `v31_ghost_late_egg_harvest.jsonl`, `v32_ghost_goose_route_pickup.jsonl`, and `v33_ghost_order_timing.jsonl`; scripts are in `submission_64/tools/`.

### V34-V37: earlier Ghost route windows

I tested a route substitution before the known step-576 suffix. Seven routes from step 552, followed by route 110 at step 576, all regressed; route 103 was best at **-$1,365**. Shortening the best branches to 12 turns did not help (best **-$1,451**). Starting from step 528 gave a best of **-$1,288** with route 110; other routes scored -$1,630 to -$2,297. Refining route 110's start produced -$1,288 at steps 504/516, -$1,267 at 540, and **-$1,211 at 564**, which ties V28 because the action window effectively rejoins the proven route at step 576. All runs had `shops_ok=true`. These results support keeping the existing suffix start at step 576. V28 remains the best exact Ghost replay at -$1,211; no recovery or promotion. Artifacts: `submission_64/runs/v34_ghost_step552_route_screen.jsonl`, `v35_ghost_step552_short_route.jsonl`, `v36_ghost_step528_route_screen.jsonl`, and `v37_ghost_route110_start_refinement.jsonl`; scripts are under `submission_64/tools/`.

### V38: final wheat trade size

Scaling the step-700 wheat purchase and step-701 wheat sale together from 70 units to 80 left Ghost unchanged at **-$1,211**; quantities 90 and 100 worsened it to **-$1,223** and **-$1,231**. The 70-unit trade remains best. All three replays had `shops_ok=true`; V28 remains the best Ghost replay, still short of a win. Artifact: `submission_64/runs/v38_ghost_final_wheat_trade.jsonl`; reproducer: `submission_64/tools/v38_ghost_final_wheat_trade_screen.py`.

### V39: step-696 carrot sale for one hire

Replacing V28's last step-696 `HIRE` with `SELL CARROT 27` scored **-$1,416**, $205 below V28. This matches the earlier finding that late worker capacity is worth more than an extra sale, even though carrots sell before Ghost's turn-697 dump (replay frame 698). Reject the swap. Artifact: `submission_64/runs/v39_ghost_step696_carrot_hire_swap.jsonl`; reproducer: `submission_64/tools/v39_ghost_step696_carrot_hire_swap.py`.

### V40-V45: final-turn inventory and wheat timing

Earlier delivery of loaded hands missed a ripe wheat harvest and ended at **-$2,057** (V40); an earlier egg delivery ended at **-$1,293** (V41). Converting five wheat plantings to strawberries on the goose branch was excessive: V42 scored **-$2,294**, **-$1,908**, and **-$1,915** at strawberry scales 33, 36, and 39. V43 tested those planting slots one at a time; results ranged from **-$1,273** to **-$1,420**. V44 switched route 9110 to route 3110 at step 264 and tied V28 at **-$1,211**, since their later planting schedules match.

V45 split the 47-wheat sale between steps 696 and 697 to precede Ghost's wheat sale. Step-696 quantities 36, 40, and 44 ended at **-$1,223**, **-$1,221**, and **-$1,221**; quantities 46 and 47 tied V28 at **-$1,211**. These exact-replay timing screens do not recover Ghost. V28 remains the best named counterfactual at **8/9** clone/similar losses recovered overall and is still experimental; Sub62 remains unchanged. Artifacts and reproducers are `submission_64/runs/v40_ghost_early_cargo_delivery.jsonl` through `v45_ghost_wheat_front_run_split.jsonl` and `submission_64/tools/v40_ghost_early_cargo_delivery.py` through `v45_ghost_wheat_front_run_split.py`.
