# Sub64: clone-loss recovery research

Sub64 is an isolated experiment derived from frozen Sub62. Sub62's `dist/main.py` remains unchanged and remains the incumbent.

## Recorded loss results

The day-11 crop expansion converts 11 wheat plantings to strawberries for the Ghost Rule and carbonapi shop pairs. Against their official pinned replays it improves margins by $5,391 and $3,161, but leaves both losses unresolved at -$3,443 and -$4,565.

`tools/clone_composite_v2.py` combines that expansion with shop-pair route choices, a step-504 route continuation based on the third shop, the Sub63 `hzoff` sale setting, and a Crazy Spirits-only premium-stock dump. `tools/clone_composite_v3_goose.py` adds a day-6 trade of one cow for an earlier goose on Ghost Rule. The v3 composite flips 7 of 9 Sub62 clone/similar loss tapes. A v4 change routes carbonapi's shop pair to raw route 123; the full nine-tape screen retains 7 flips and improves carbonapi from -$4,006 to -$3,577. Ghost Rule remains at -$2,487. Sub62's replay margins match official outcomes exactly on all nine, and candidate shop handling succeeds on all nine.

Further fixed-tape screens rejected converting day-12 wheat plantings as well (Ghost -$3,774; carbonapi -$4,877), adding day-10 plantings (Ghost -$4,359; carbonapi -$6,040), three earlier-goose routes against Ghost (final margins -$8,187, -$8,006, and -$9,041), extra land without a new route (-$4,000 relative to the day-11 candidate), and a day-0 melon conversion sweep. Carbonapi's action stream from its day-12 expansion does not transfer as a tape: it ended at -$71,822. The replay shows its expansion buys the SE quadrant and 12 strawberry seeds at step 290, then uses additional workers to plant there. A transferable worker plan remains to be built.

The Ghost day-6 cow-to-goose trade improves its composite margin by about $1,000. Adding a goose without replacing a cow and replacing both day-6 cows both perform worse.

The carbonapi expansion-maintainer screen was rejected. It attempted to buy SE and 12 strawberry seeds, then assign units to expanded strawberries, but all hire orders were omitted because the base market list was full. The assignment loop also diverted the main farmer from the incumbent route. On the official carbonapi tape, the candidate ended at -$164,935 (day-11 parent: -$4,565; Sub62: -$7,726). The trace shows 51 strawberries at day 13 falling to 4 by day 25, with no hands hired. This is a broken prototype, not evidence against a correctly staffed expansion policy.

Further recovery screens found no flip. Existing-route substitutions left the Ghost replay below zero; the best on carbonapi was raw route 123 plus the current market adjustment at -$3,577, $429 better than the K11 composite but still a loss. A day-6 cow-to-goose change on route 123 worsened carbonapi to -$7,466. Strawberry sale-rate changes did not improve carbonapi beyond -$4,006; Ghost's best tested value was -$2,484. The late premium-stock dump worsened Ghost by $82 and carbonapi by $1,263. A route-preserving SE expansion still fell to -$50,045; on the paired screen, our final cash dropped from $146,502 to $108,606 while carbonapi rose from $150,508 to $158,651. Extra land and labor therefore remain rejected for this candidate.

## Status

**Experimental, not promoted.** The composite is tuned to observed shop contexts, still loses two of the nine clone/similar replays, and has not been checked on fresh paired seeds in both seats. Do not replace or modify the Sub62 incumbent based on these screens.

## Artifacts

- `runs/clone_composite_v2.jsonl`: combined nine-loss screen.
- `runs/strawberry_11.jsonl`, `runs/strawberry_days11_12.jsonl`: crop expansion screens.
- `runs/strawberry_days10_11.jsonl`: earlier crop-window screen.
- `runs/ghost_goose_route_screen.jsonl`: earlier-goose route screen.
- `runs/clone_composite_v3_goose.jsonl`: latest nine-loss composite screen.
- `runs/clone_composite_v4_rawcarbon.jsonl`: full nine-loss screen with carbonapi on raw route 123.
- `runs/carbonapi_fourth_land.jsonl`, `runs/carbonapi_mimic_after_expansion.jsonl`, and `runs/strawberry_melon_k_sweep.jsonl`: rejected expansion/crop screens.
- `runs/strawberry_sale_rate_sweep.jsonl`, `strawberry_sale_rate_high.jsonl`, `clone_route_alternative_sweep.jsonl`, and `clone_premium_dump.jsonl`: sale, route, and premium-dump screens for the two unresolved losses.
- `runs/carbonapi_route_preserving_expansion.jsonl` and `carbonapi_route_preserving_trace.jsonl`: rejected expansion attempt and cash/plot trace.
- `tools/`: builders and pinned replay screen scripts.

## Late-season follow-up

Daily cash traces show both losses reversing late: Ghost falls from +$4,635 on day 26 to -$2,359 at the end, while carbonapi falls from +$2,848 to -$3,577. Adding carrot, tomato, or melon to the race-reservation set worsened both outcomes. Cutting late bulk wheat purchases or late hires also hurt; trading one to three hires for market slots was worse, and a final-turn inventory dump made no change. These screens leave route and production decisions as the main unresolved levers.

- `runs/v5_daily_113851390.jsonl`, `runs/v5_daily_113854661.jsonl`: daily cash margin traces.
- `runs/v5_late_orders_113851390.jsonl`, `runs/v5_late_orders_113854661.jsonl`: late-turn market and margin traces.
- `runs/clone_race_other_items.jsonl`, `clone_late_wheat_buy_sweep.jsonl`, `clone_late_hire_sweep.jsonl`, `clone_late_hire_slot_sweep.jsonl`, `clone_final_stock_dump.jsonl`: rejected late-market alternatives.
- Corresponding screen scripts are `clone_race_other_items.py`, `clone_late_wheat_buy_sweep.py`, `clone_late_hire_sweep.py`, `clone_late_hire_slot_sweep.py`, `clone_final_stock_dump.py`, `trace_v5_losses.py`, and `trace_v5_late_orders.py`.

## Selective crop screen

The best Ghost variant now converts six of the first 11 late wheat planting slots to strawberries, leaving indices 0, 2, 3, 5, and 10 as wheat; scale 36/33 gives **-$1,662** on the official Ghost replay. The full nine-loss screen preserves **7/9** wins; carbonapi remains -$3,577. Neighboring K=5/K=6 crop schedules do not flip Ghost. Carbonapi's best selected K=10 planting subset remains -$3,815, worse than its raw route at -$3,577. This remains experimental pinned-replay evidence.

- `runs/clone_composite_v7_ghost_k6.jsonl`: full nine-loss screen.
- `runs/ghost_strawberry_slot_sweep.jsonl`, `ghost_strawberry_pair_sweep.jsonl`, `ghost_strawberry_triple_sweep.jsonl`, `ghost_strawberry_quad_sweep.jsonl`, `ghost_strawberry_penta_sweep.jsonl`, `ghost_strawberry_hexa_sweep.jsonl`, and `ghost_k6_sale_scale_sweep.jsonl`: Ghost crop count/position search.
- `runs/carbon_strawberry_slot_sweep.jsonl`: carbonapi K=10 slot search.
- Reproducers: `clone_composite_v7_ghost_k6.py`, `ghost_strawberry_slot_sweep.py`, `ghost_strawberry_pair_sweep.py`, `ghost_strawberry_triple_sweep.py`, `ghost_strawberry_quad_sweep.py`, `ghost_strawberry_penta_sweep.py`, `ghost_strawberry_hexa_sweep.py`, `ghost_k6_sale_scale_sweep.py`, and `carbon_strawberry_slot_sweep.py`.

The completed v7 screen uses a 36/33 strawberry sale scale and confirms margins of **-$1,662** for Ghost and **-$3,577** for carbonapi, with the other seven clone/similar losses still positive. It does not recover all losses and is not promoted.

A complete 30-variant one-slot swap search around the selected Ghost K=6 planting set found no stronger neighbor; its best result was -$1,778. Full rows are in `runs/ghost_strawberry_k6_2opt.jsonl`, produced by `tools/ghost_strawberry_k6_2opt.py`.

## Previous best: v11

The v11 candidate inherits v9's separate K=6 strawberry planting sets by shop pair: Ghost indices 1, 4, 6, 7, 8, 9 at scale 36/33; carbonapi indices 0, 1, 4, 7, 8, 9 at scale 45/33. It adds two carbonapi sale-order substitutions. Its nine-loss screen confirms seven positive margins, with Ghost at **-$1,662** and carbonapi at **-$2,914**. The other seven results and all shop schedules remain intact. Both target losses remain unresolved; this pinned-replay candidate is experimental and not promoted.

Carbon's scale-45 slot set beat all 30 one-swap neighbors (best neighbor -$3,191) and its K=5/K=7 brackets (best -$3,204). Exact-prefix route splices did not improve it. Artifacts: `runs/clone_composite_v9_dual_k6.jsonl`, `carbon_k6_sale_scale_sweep.jsonl`, `carbon_k6_scale45_2opt.jsonl`, `carbon_kcount_bracket.jsonl`, and `clone_route_suffix_splice.jsonl`; builders: `tools/clone_composite_v9_dual_k6.py`, `tools/carbon_k6_sale_scale_sweep.py`, `tools/carbon_k6_scale45_2opt.py`, `tools/carbon_kcount_bracket.py`, and `tools/clone_route_suffix_splice.py`.

The next v9 screens rejected all six single-plot melon substitutions on Ghost (best -$1,666) and replacing one day-start hire with an unscheduled sale on either target. The hire/sale trade ranged from -$1,867 to -$3,979 for Ghost and -$3,472 to -$5,658 for carbonapi; v9 remains best at -$1,662 and -$3,142. The order audit confirms that the 10-order cap binds on some day starts, but keeping the hire produced more value than freeing one sale slot. Daily state and late order artifacts are under `runs/v9_daily_*.jsonl`, `runs/v9_late_orders_*.jsonl`, `runs/ghost_k6_melon_slot_sweep.jsonl`, and `runs/v9_late_market_slot_sweep.jsonl`.

Swapping a low-value sale order for a held product without dropping a hire improved carbonapi by $192 at step 624 and by $89 at step 552. The combined fixed-replay candidate ends at **-$2,914**; its full nine-loss screen preserves **7/9** positive margins, leaves all other rows unchanged, and handles all nine shop schedules. A wider Ghost sweep found no improvement over **-$1,662**. The two large losses remain; these changes are experimental and not promoted. Artifacts: `runs/v9_carbon_late_sell_order_sweep.jsonl`, `v9_ghost_late_sell_order_sweep.jsonl`, `carbon_v10_combine_552.jsonl`, and `clone_composite_v11_carbon_swap.jsonl`; scripts: `tools/v9_late_sell_order_swap.py`, `tools/carbon_v10_combine_552.py`, `tools/clone_composite_v10_carbon_swap.py`, and `tools/clone_composite_v11_carbon_swap_screen.py`.

A day-15 crop conversion count sweep and day-26/27 full-stock sale timing checks did not improve either remaining loss. The route trace showed that two day-15 `PLANT` commands target occupied strawberry plots; excluding those and matching seed purchases to valid slots still regressed both tapes. See `runs/clone_loss_farm_compare.jsonl`, `runs/late_strawberry_slots_*.jsonl`, `runs/late_strawberry_day15_valid_count_sweep.jsonl`, and `runs/ghost_preburst_strawberry_sweep.jsonl`, produced by `tools/compare_clone_loss_farms.py`, `late_strawberry_cycle_sweep.py`, `trace_late_strawberry_slots.py`, and `ghost_preburst_strawberry_sweep.py`.

Adding EGG to Ghost's existing race reservation had no effect on its pinned replay. A daily animal-state trace shows that both sides reach six geese by day 11, with broadly similar feed/care completion afterward; further work should target early goose routing or egg-producing throughput. See `runs/ghost_egg_race_sweep.jsonl` and `runs/ghost_animal_care_trace.jsonl`.

## Strawberry timing follow-up

The day-26 age trace suggested staggering the six v11 strawberry conversions across neighboring planting days. Exact replay traces confirmed empty destinations for day-10 and day-12 wheat planting slots. Moving one, two, or three plants from day 11 to day 10 or day 12, while moving the matching seed purchases and preserving the total strawberry count, reduced both margins in every case. Best one-plot shifts were Ghost **-$3,046** on day 10 and **-$3,168** on day 12, versus v11 **-$1,662**; carbonapi was **-$4,184** and **-$4,045**, versus v11 **-$2,914**. Larger shifts were progressively worse. This rejects the simple adjacent-day cohort-staggering change on these pinned tapes; v11 remains the best recorded candidate and experimental, not promoted.

- `runs/stagger_plant_slots_113851390.jsonl` and `_113854661.jsonl`: exact-replay planting destination traces.
- `runs/stagger_strawberry_day10_sweep.jsonl` and `stagger_strawberry_day12_sweep.jsonl`: paired seed/plant timing sweeps.
- Reproducers: `tools/trace_stagger_plant_slots.py`, `tools/stagger_strawberry_day10_sweep.py`, and `tools/stagger_strawberry_day12_sweep.py`.

The v11 daily cash trace narrows the remaining losses to the final cash race: Ghost is ahead by $5,172 at day 26, then only $958 at day 27; carbonapi is ahead by $2,192 at day 26, then behind by $1,589 at day 27. By day 29, strawberry plots are gone on our side in both replays, while wheat and carrot remain in the field and shed. This points the next screen toward day-27-to-final order/harvest throughput and rival late production, rather than more adjacent-day strawberry timing. See `runs/v11_daily_113851390.jsonl` and `v11_daily_113854661.jsonl`, produced by `tools/trace_v11_losses.py`.

The joined endgame action trace showed Ghost's opponent requesting 31 strawberries on day 29 while our v11 field has none. I screened four valid day-19 wheat slots individually and in small counts. The least harmful new Ghost variant was one conversion at step 476, at **-$2,000**, still $338 below v11's -$1,662. Carbonapi's best single slot was -$3,189, below v11's -$2,914. The step-467 v12 build scored -$2,128 on Ghost; its full nine-loss screen preserves 7/9 positive margins and all `shops_ok=true`, but recovers neither target loss. V11 remains the best candidate. Artifacts: `runs/v11_endgame_orders_113851390.jsonl`, `v11_endgame_orders_113854661.jsonl`, `runs/final_strawberry_slots_113851390.jsonl`, `final_strawberry_slots_113854661.jsonl`, `final_strawberry_day19_sweep.jsonl`, `final_strawberry_day19_slot_sweep.jsonl`, and `clone_composite_v12_ghost_lateberry.jsonl`; scripts: `tools/trace_v11_endgame_orders.py`, `tools/trace_final_strawberry_slots.py`, `tools/final_strawberry_day19_sweep.py`, `tools/final_strawberry_day19_slot_sweep.py`, and `tools/clone_composite_v12_ghost_lateberry_screen.py`.

A late zero-stock sell-order swap replaced oversized fertilizer sell requests with available shed stock. It lowered the all-nine positive count from v11's 7/9 to 4/9 and worsened both target replays (Ghost -$2,057, carbonapi -$2,988). Reject this general overlay. Artifact: `runs/clone_composite_v13_zero_stock_swap.jsonl`; builder/screen: `tools/clone_composite_v13_zero_stock_swap_screen.py`.

## Latest screen

A Ghost-pair-only `MILK`/`WOOL` race reservation improved that replay from -$2,487 to -$2,359. Gating it to `BRUNCH_SPOT|SMOOTHIE_SHOP` and retaining race-off for carbonapi preserves **7/9** positive replay margins on the full nine-loss screen; carbonapi remains -$3,577. Sweeping Ghost's race horizon defaults, maximum, margin, gap, and lookahead window had no further effect. The pair-gated result is still a fixed-opponent replay counterfactual.

- `runs/clone_composite_v5_ghost_race.jsonl`: full nine-loss screen with Ghost-only milk/wool race reservation.
- `runs/ghost_race_parameter_sweep.jsonl`: one-factor Ghost race-setting sweep; no additional gains.
- `tools/clone_composite_v5_ghost_race.py` and `tools/ghost_race_parameter_sweep.py`: reproducible screen scripts.

## Carbon tape experiment: v18

The official carbonapi replay reveals an almost exact rival action prefix through step 143 once the ordered first two shops are known. V18 uses that recorded action tape only for `FARMERS_MARKET|SMOOTHIE_SHOP`, starting at step 144, and reorders the sell requests by live value at steps 673, 692, and 694. The pinned nine-loss screen is **8/9 positive**: carbonapi is recovered to **+$211**, while Ghost remains **-$1,662**; the other seven positive results remain unchanged and `shops_ok=true` on all nine. This is an experimental fixed-tape counterfactual, not live opponent validation or a promoted policy.

Ghost's step-698 trace shows the candidate ahead by $3,089 before the rival's large final-day strawberry sell and down $1,451 after it. Our shed has 10 wheat and 7 fertilizer, versus the rival's 21 strawberries plus other stock. Six same-count swaps moving a day-11 strawberry conversion to a validated day-19 empty wheat slot all regressed to **-$2,414 through -$2,679**. Replacing the step-698 fertilizer sell with wheat alone ended at -$1,668; selling both wheat and fertilizer matched the -$1,662 baseline. No Ghost countermeasure from this screen is retained.

- `runs/clone_composite_v18_carbon_pair_route.jsonl`: complete nine-loss screen.
- `runs/v11_endgame_orders_113851390.jsonl`: Ghost final-day action, stock, and price trace.
- `runs/ghost_late_strawberry_swap_sweep.jsonl` and `runs/ghost_step698_sale_screen.jsonl`: rejected Ghost counterfactuals.
- Reproducers: `tools/clone_composite_v18_carbon_pair_route_screen.py`, `tools/ghost_late_strawberry_swap_sweep.py`, and `tools/ghost_step698_sale_screen.py`.

The two-upload public sample was then expanded to all **76 public games** (40 from submission 56587176 and 36 from 56587416). V18's shop-pair-only gate collided with three unrelated opponents on the same pair: Pilea55 fell from +$922 to -$5,457, SoedaHaruto from +$1,474 to -$11,127, and David Wang from +$1,131 to -$13,331. Reject v18's broad gate.

V20 gates the carbon route on the public opponent-minus-own cash lead at step 144 being greater than $50. On the four games with the shop pair, observed official cash gaps were +$90 for carbonapi, -$1 for Pilea55, and -$8 for both SoedaHaruto and David Wang. V20 scores +$211, +$3,368, +$1,751, and +$767 respectively. V21 also maps the unique `PIZZA_SHOP|SMOOTHIE_SHOP` game in the 76-game sample to route 123; Raster0x2a improves from -$608 to +$532 (official Sub62 margin +$103).

The consolidated v21 counterfactual has **72/76 wins**, versus Sub62's 64/76, with **8 losses flipped to wins and no new losses**. A Ghost-only suffix moves its margin from -$1,662 to **-$1,227**, leaving the aggregate at 72/76 and clone/similar recovery at 8/9. The full v22 table starts from the 76-game V21 result and replaces only Ghost's row after exact pinned reruns; the `BRUNCH_SPOT|SMOOTHIE_SHOP` pair appears once in the 76-game sample. This remains fixed-opponent replay evidence. V22 is experimental, not promoted; Sub62 remains untouched.

Ghost strawberry sell-scale windows starting at steps 432, 480, or 528 matched -$1,662; starts at 576 or later worsened it to -$1,687 through -$1,737. Those timing changes do not solve the remaining loss.

The full-season Ghost animal trace shows our route has one goose versus the rival's two on day 6, reaches five versus five by day 10, and reaches six versus six by day 11. Feeding and care miss patterns vary by day afterward; this trace has not yet identified a change that explains or recovers the final $1,662 deficit. Artifact: `runs/v21_ghost_animal_trace.jsonl`; reproducer: `tools/trace_v21_ghost_animals.py`.

The trace's candidate egg sell requests total 181 through day 28 versus Ghost's 199. Increasing the Ghost route's egg sell quantities by 5% to 200% produced margins from -$1,773 to -$1,783, below the -$1,662 baseline; extra requests either had no available stock or worsened price timing. Reject this overlay. Artifact: `runs/ghost_egg_sell_scale_sweep.jsonl`; reproducer: `tools/ghost_egg_sell_scale_sweep.py`.

Late route continuation improved Ghost further. Starting route 105 at step 600, route 103 at step 624, and route 110 at step 636 yielded -$1,231. Selling 47 wheat instead of 36 at step 696 adds $4, giving the named V22 candidate at -$1,227. Holding any route past the normal step-648 terminal reset worsened the result; nearby transition times and alternate day-25 sales also failed. Adding one late strawberry plot under the new suffix fell to -$1,571 or -$1,697. Ghost remains a loss. Artifacts: `runs/ghost_late_route_continuation_sweep.jsonl`, `ghost_route_start_refinement.jsonl`, `ghost_two_stage_route_sweep.jsonl`, `ghost_hold_late_route_sweep.jsonl`, `ghost_suffix_step696_wheat_screen.jsonl`, `ghost_suffix_step698_screen.jsonl`, and `ghost_suffix_lateberry_screen.jsonl`.

- `../submission_62/runs/official62/v18_both_sub62_batches.jsonl`: the 76-game v18 screen.
- `../submission_62/runs/official62/v20_both_sub62_batches.jsonl` and `../submission_62/runs/official62/v21_both_sub62_batches.jsonl`: consolidated counterfactuals.
- `../submission_62/runs/official62/v22_both_sub62_batches.jsonl`: consolidated V22 results after Ghost's exact replay rerun.
- `runs/clone_composite_v20_carbon_route_gate.jsonl`, `runs/clone_composite_v21_raster_route.jsonl`, `runs/raster0x2a_route_recovery.jsonl`, and `runs/ghost_strawberry_sale_window_sweep.jsonl`: focused reruns and sweeps.
- `runs/clone_composite_v22_ghost_suffix.jsonl`: exact Ghost rerun under V22.
- Reproducers: `tools/screen_v18_both_sub62_batches.py`, `tools/screen_v20_carbon_route_gate.py`, `tools/merge_v20_both_sub62_screens.py`, `tools/screen_v21_raster_route.py`, `tools/merge_v21_both_sub62_screens.py`, and `tools/ghost_strawberry_sale_window_sweep.py`.

## Ghost final-turn and strawberry-timing follow-up

Changing the step-717 milk and step-718 egg sell quantities across six variants had no effect: every exact replay stayed at **-$1,227**, with `shops_ok=true`. The trace shows those sell requests had no corresponding shed stock.

A 12-case additional late-strawberry screen converted one wheat seed/plant action on days 13?18. The best case was day 15, step 380, at **-$1,221**; the other cases ranged from -$1,317 to -$1,856. This six-dollar gain does not flip Ghost. The exact trace for step 380 confirms no strawberry stock remained at the final step, so this planting does not counter the rival's day-29 sell directly.

Holding existing strawberry sell orders until step 698 was also rejected: holding from step 624, 648, and 672 scored **-$7,410**, **-$2,816**, and **-$2,227**; holding from step 696 made no change at **-$1,227**. These exact results leave V22 as the best named counterfactual, with Ghost still unresolved and the 76-game aggregate unchanged at 72/76. Artifacts and reproducers: `runs/ghost_v22_last_sell_screen.jsonl`, `tools/ghost_v22_last_sell_screen.py`, `runs/ghost_late_strawberry_timing_screen.jsonl`, `tools/ghost_late_strawberry_timing_screen.py`, `runs/ghost_d15_s380_trace.jsonl`, `runs/ghost_v22_strawberry_hold_screen.jsonl`, and `tools/ghost_v22_strawberry_hold_screen.py`.

## Step-636 route and final berry recovery screens

At the proven step-636 Ghost suffix transition, route 110 remains best at **-$1,227**. Routes 0, 100, 105?107, 112, and 120, 123, 125 produced -$1,229; route 103 produced -$1,238. Routes 1, 9, and 128 caused large regressions. No route ID at that transition flips Ghost. Exact rows: `runs/ghost_suffix636_route_screen.jsonl`; reproducer: `tools/ghost_suffix636_route_screen.py`.

The day-15 step-380 strawberry still had one ripe unit on day 29, but no unit collected it. A forced harvest and shed delivery sold that unit yet reduced the replay from -$1,221 to **-$1,722** when assigned to the main farmer, and to **-$2,180** when assigned to the nearest hand. The 18-turn delivery displaces more valuable route work than the final berry earns; reject this recovery overlay. Artifacts: `runs/ghost_d15_s380_plot_life.jsonl`, `ghost_d15_s380_day29_positions.jsonl`, `ghost_d15_s380_late_harvest.jsonl`, and `ghost_d15_s380_harvest_hand_screen.jsonl`; reproducers: `tools/ghost_d15_s380_late_harvest.py` and `tools/ghost_d15_s380_harvest_hand_screen.py`.

## V23 Ghost route suffix

A four-stage route search improved the exact Ghost replay to **-$1,211**, from V22's -$1,227. The best chain is route 110 from step 576, route 105 from step 600, route 100 from step 624, and route 110 from step 636; the step-696 wheat sale remains 47. All stages are gated to `BRUNCH_SPOT|SMOOTHIE_SHOP`, which appears once in the 76-game sample. The named agent reproduced -$1,211 with `shops_ok=true`.

The step-576 route screen found route 110 clearly best. At step 600, routes 105/106/107/112/120/123/125 tied on this branch, while alternatives were worse. Route 100 was best at step 624. The step-636 choice and start-time refinements changed the result by at most a few dollars; the chain above is best. Holding strawberries and selling them just before Ghost's day-29 dump worsened the margin to -$1,585 through -$2,225.

The updated 76-game table remains **72/76 positive** and recovers **8/9** clone/similar losses; Ghost still loses by $1,211. This is fixed-replay evidence and remains experimental, not promoted. Sub62 remains untouched. Artifacts: `runs/clone_composite_v23_ghost_suffix.jsonl`, `../submission_62/runs/official62/v23_both_sub62_batches.jsonl`, and route/market screens `runs/ghost_suffix576_cross_time_screen.jsonl`, `ghost_suffix576_600_route_screen.jsonl`, `ghost_suffix576_624_route_screen.jsonl`, `ghost_suffix576_636_route_screen.jsonl`, `ghost_suffix_start_refinement_v23.jsonl`, `ghost_suffix624_start_refinement_v23.jsonl`, and `ghost_pre_dump_strawberry_screen.jsonl`. Reproducers: `tools/screen_v23_ghost_suffix.py`, `tools/merge_v23_both_sub62_batches.py`, and the corresponding `ghost_suffix576_*_screen.py` scripts.

## V24/V25 live validation follow-up (2026-09-27)

The V23 late-route suffix was gated on the public step-576 opponent-minus-own cash gap, with the route chain enabled only when our farm led. The Ghost replay has a -$4,869 gap and remains **-$1,211** with the gate; in the fresh Sub62 head-to-head seed, the gaps are +$4,106 and +$4,478. The gate correctly separates those observed contexts, but loses **-$3,387 / -$4,129** live, worse than V23's **-$2,979 / -$3,452**. Reject V24 as a live countermeasure.

A seven-choice step-576 live route screen across both seats on seed 741339027 found the V23 chain best (mean margin **-$3,215.50**). Fixed routes 105/120/123/125 tied at -$3,586.50 mean; route 100 scored -$3,945.50 and route 103 -$4,582. None flipped either seat. This is one paired seed and remains screening evidence.

V23 is still the best fixed-replay counterfactual: **72/76** positive on the two Sub62 upload batches, including **8/9** clone/similar losses recovered. Ghost remains unresolved at -$1,211. No candidate is promoted; Sub62 remains frozen. Artifacts: `runs/v23_step576_gate_state.jsonl`, `runs/clone_composite_v24_ghost_gap_gate.jsonl`, `runs/v25_step576_live_routes.jsonl`; scripts: `tools/trace_v23_step576_gate_state.py`, `tools/screen_v24_ghost_gap_gate.py`, and `tools/screen_v25_step576_live_routes.py`.

## V26-V28 Ghost isolation and paired validation (2026-09-27)

I isolated the late route suffix on frozen Sub62's default route 105. It scores **-$8,879** on Ghost (Sub62 is -$8,834) and yields clean paired live margins of **-$23 / -$844** on seed 741339027. The early Ghost route transplant, not the late suffix alone, accounts for the replay recovery.

Ablating the day-6 goose trade while retaining the strawberry route gives Ghost **-$3,122** without the suffix and **-$2,650** with the four-stage suffix. Clean paired live results on the original seed remain negative: **-$3,896 / -$4,071** without the suffix and **-$3,290 / -$3,493** with it. The goose graft helps the pinned tape, but the strawberry version is the better live direction on this seed.

At step 144, Ghost's opponent-minus-own cash gap is **-$575**; the original-seed live Sub62 mirror is tied at **$0**. V28 routes to the goose variant only when this gap is negative, otherwise it retains the strawberry variant. It reproduces Ghost at **-$1,211** with `shops_ok=true`. On the original seed V28 still loses **-$3,295 / -$3,513**. Across 12 disjoint holdout seeds (24 seat-swapped games), it scores **12 wins and 12 losses**, mean margin **+$13.25**. Including the original seed gives 12/26 wins and **-$249.62** mean margin. No errors or forfeits occurred. This is inconclusive and does not meet the paired live promotion gate.

A mixed-process diagnostic initially ran the pinned replay helper before dynamic games; that helper patches engine globals. I excluded those dynamic rows and reran the controls with live games first or in the separate `eval_harness` process. The results above are the clean reruns.

The all-76 pinned V23/V28 counterfactual remains **72/76 positive** and recovers **8/9** clone/similar losses, but Ghost remains negative by **$1,211**. Keep the candidate experimental and Sub62 unchanged. Artifacts: `submissions/submission_64/runs/clone_composite_v26_baseline_ghost_suffix.jsonl`, `v27_ghost_goose_ablation.jsonl`, `clone_composite_v28_state_gated_goose.jsonl`, and `v28_paired_live.jsonl`; reproducing scripts are under `submissions/submission_64/tools/`.


## V29-V33 Ghost endgame follow-up

The corrected V28 trace shows Ghost's market action submitted on turn 697 (recorded in replay frame 698) swings the margin from **+$3,826** at observation step 697 to **-$595** at observation step 698. That action sells 18 strawberries, 18 wheat, 12 carrots, 3 more strawberries, 3 milk, and 4 eggs. Our route sold 27 carrots on step 697 and harvested all ripe wheat/carrot plots by step 716. Harvesting and routing four late goose eggs instead dropped the final margin to **-$2,379** or **-$1,533**, so both detours are rejected.

Strawberry sell scale 38 gained only $1 over V28. Moving the 27-carrot sale to step 696 and selling the held 47 wheat at step 697 scored **-$1,286**, $75 worse than V28. Reject the timing change. V28 remains at **-$1,211** on Ghost and is experimental; Sub62 is unchanged. Artifacts: `runs/v29_ghost_strawberry_scale.jsonl`, `v30_ghost_endgame.jsonl`, `v31_ghost_late_egg_harvest.jsonl`, `v32_ghost_goose_route_pickup.jsonl`, and `v33_ghost_order_timing.jsonl`; scripts are in `tools/`.

## V34-V37 earlier Ghost route screens

Seven alternate routes starting at step 552 and rejoining the V28 step-576 suffix all lost ground; route 103 was best at **-$1,365**. A 12-turn version was no better. Starting at step 528 had a best of **-$1,288** (route 110). Refining route 110's start yielded -$1,288 (steps 504/516), -$1,267 (540), and **-$1,211** (564), tying V28. All replay runs retained `shops_ok=true`. No route window beats the step-576 suffix, which remains the best counterfactual at -$1,211. Sub62 stays frozen. Results: `runs/v34_ghost_step552_route_screen.jsonl`, `v35_ghost_step552_short_route.jsonl`, `v36_ghost_step528_route_screen.jsonl`, and `v37_ghost_route110_start_refinement.jsonl`; scripts are in `tools/`.

## V38 final wheat trade

Increasing the step-700 buy and step-701 sale from 70 wheat to 80 made no change; 90 and 100 were worse (**-$1,223** and **-$1,231** vs V28 at **-$1,211**). Keep 70; Ghost remains unresolved. All exact replay rows had `shops_ok=true`. Artifact: `runs/v38_ghost_final_wheat_trade.jsonl`; reproducer: `tools/v38_ghost_final_wheat_trade_screen.py`.

## V39 step-696 carrot sale

Replacing the final step-696 hire with a sale of the 27 stored carrots reduced Ghost's result to **-$1,416** (V28: -$1,211). The extra worker is worth more than the immediate sale on this replay, even with the carrot sale preceding Ghost's turn-697 dump (replay frame 698). Reject the swap. Artifact: `runs/v39_ghost_step696_carrot_hire_swap.jsonl`; reproducer: `tools/v39_ghost_step696_carrot_hire_swap.py`.

## V40-V45 Ghost final-turn screens

Earlier delivery of loaded hands did not create enough value: V40 missed a ripe wheat harvest and ended at **-$2,057**; V41's early egg delivery ended at **-$1,293**. Converting five wheat plantings to strawberries on the goose branch was too much at once (V42: **-$2,294** at scale 33, **-$1,908** at 36, and **-$1,915** at 39). Testing those five slots one at a time (V43) gave **-$1,273** to **-$1,420**; all regressed from V28. Switching from route 9110 to route 3110 at step 264 (V44) tied V28 at **-$1,211**, because the late planting schedules already match.

V45 split the 47-wheat sale between step 696 and step 697 to sell ahead of Ghost's wheat order. Quantities of 36, 40, and 44 on step 696 ended at **-$1,223**, **-$1,221**, and **-$1,221**. Quantities of 46 and 47 tied V28 at **-$1,211**. Order timing does not recover the loss. Keep V28 as the best exact-replay candidate at **8/9** recovered clone/similar losses overall; it remains experimental and Sub62 stays frozen. Artifacts: `runs/v40_ghost_early_cargo_delivery.jsonl` through `runs/v45_ghost_wheat_front_run_split.jsonl`; reproducers: `tools/v40_ghost_early_cargo_delivery.py` through `tools/v45_ghost_wheat_front_run_split.py`.

## V57-V76 late helper and sale-timing follow-up

Two extra day-27 hands, hired at steps 649 and 650 and assigned to unmet farm work, improved Ghost from **-$1,211** to **-$580**. The exact trace shows the managed helper harvested additional strawberries; adding more hands, day-28 hiring, animal-only work, or early milk sales did not improve the result. Selling the resulting 39 strawberries at step 674, ahead of the opponent's later strawberry orders, raised the margin to **-$358**. Adding five eggs at the same turn gives **-$356**, the best observed result. Selling strawberries at step 673 or steps 675-681 scored worse; splitting the order across steps 673-674 also failed to beat step 674 alone. The late animal redirect was score-neutral. Every exact replay screen reported `shops_ok=true`.

This remains a fixed-opponent loss, so Ghost is **not recovered**. The prior two-upload screen remains 72/76 wins and 8/9 clone/similar losses recovered; the step-674 gate is unique to Ghost in that sample and does not change those counts. No full 76-game rerun or live paired validation has been done for these latest variants. Keep Sub62 frozen and the V72 result experimental. Artifacts: `runs/v57_ghost_extra_day27_hand.jsonl`, `v60_ghost_extra_day27_hand_maturity.jsonl`, `v61_ghost_extra_day28_hand.jsonl`, `v65_ghost_animal_focused_second_hand.jsonl`, `v66_ghost_third_day27_hand.jsonl`, `v67_ghost_sell_helper_strawberries.jsonl`, `v68_ghost_strawberry_qty_sweep.jsonl`, `v71_ghost_strawberry_sale_timing.jsonl`, `v72_ghost_early_endgame_sales.jsonl`, `v74_ghost_late_animal_redirect.jsonl`, `v75_ghost_split_strawberry_sale.jsonl`, and `v76_ghost_milk_sale_timing.jsonl`; tools are under `submissions/submission_64/tools/`.

Additional screens found that selling all 39 strawberries at step 674 is better than any tested smaller amount (best remains **-$358**, or **-$356** with five eggs). Moving 1 strawberry to step 673 ties; moving 5 or more there loses the timing gain. Selling six wheat units alongside the strawberries has no effect. Artifacts: `runs/v77_ghost_step674_strawberry_qty.jsonl` and `runs/v78_ghost_step674_wheat_sale.jsonl`.

## V93-V116 final market and two-upload feedback

The final wheat cycle improves the V72 Ghost margin by only $3: increasing the step-708 wheat buy from 88 to 92 or more and selling at least 92 units at step 709 plateaus at **-$353**. A 42-point buy/sell grid confirms that larger requests and larger sell quantities do not improve this result. Moving the five-egg sale from step 674 to steps 697-710 lowers the margin to **-$355**; moving it to step 696 costs a hire and drops the result to **-$554**. Step 674 remains the best egg timing. All exact replay runs reported `shops_ok=true`.

Routing only the last helper, which already carries two carrots and otherwise walks toward the shed, one turn earlier lets us sell those carrots at step 709 before Ghost's second dump. This improves the replay from -$353 to **-$334**. Starting one turn earlier or later scores -$336 or -$349; splitting the delivery scores -$335. Redirecting the active actor-1 harvest route loses ground (-$575 alone, -$557 combined), and rerouting all loaded hands is substantially worse. The 2-carrot front run is the best current exact replay candidate, but Ghost remains a loss.

Adding a third helper on top of the maturity-gated V60 parent and selling all projected strawberries still regressed to **-$643**. Moving that hire from step 651 through step 654 ties at -$643, so queue timing does not repair the route cost. The earlier day-27 worker is the only clean front-run found so far. Keep the two-helper, two-carrot delivery branch as the strongest exact Ghost replay counterfactual; it remains experimental and does not flip Ghost.

The two-upload feedback artifact refreshes the one unique Ghost row in the 76-game V23 table with the latest exact replay margin. It retains **72/76 positive margins**: 37/40 for upload 56587176 and 35/36 for upload 56587416. The Ghost branch improves from -$1,211 to **-$334** but remains a loss, so the sample still recovers 8/9 clone/similar losses. This is a one-row replay refresh, not a fresh rerun of all 76 games, and is not live paired validation. Sub62 remains frozen; the candidate remains experimental.

Artifacts: `runs/v93_ghost_final_wheat_trade_qty.jsonl`, `runs/v94_ghost_final_wheat_capacity.jsonl`, `runs/v97_ghost_wheat_grid.jsonl`, `runs/v98_ghost_egg_timing.jsonl`, `runs/v99_two_upload_feedback.jsonl`, `runs/v102_ghost_final_cargo_trace.jsonl`, `runs/v103_ghost_early_carrot_delivery.jsonl`, `runs/v104_ghost_actor11_carrot_front_run.jsonl`, `runs/v105_ghost_actor11_delivery_start.jsonl`, `runs/v106_ghost_selective_cargo_delivery.jsonl`, `runs/v107_ghost_actor11_split_delivery.jsonl`, `runs/v108_ghost_actor1_cargo_front_run.jsonl`, `runs/v109_two_upload_feedback.jsonl`, `runs/v110_ghost_harvest_route_substitution.jsonl`, `runs/v111_ghost_maturity_safe_third_helper.jsonl`, and `runs/v112_ghost_third_helper_timing_results.jsonl`. Reproducers are under `tools/`, including `v102_ghost_final_cargo_trace.py` through `v112_ghost_third_helper_timing.py` and `merge_v109_two_upload_feedback.py`.

## V113-V116: final clone-loss recovery

Expanding the Ghost route from six to seven strawberry conversions and preserving wheat planting index 10 scored **-$29** when index 10 was the added conversion. Adding index 0 as the eighth conversion flips the exact replay to **+$93**; the other eighth-slot choices scored -$73, -$230, and -$49. The winning Ghost set converts indices 0, 1, 4, 6, 7, 8, 9, and 10; indices 2, 3, and 5 remain wheat. All rows had `shops_ok=true`.

The final candidate gates both the route changes and the actor-11 carrot front run to the unique `BRUNCH_SPOT|SMOOTHIE_SHOP` context. Refreshing that one row across both Sub62 upload batches yields **73/76 positive games** (38/40 and 35/36) and **9/9 positive clone/similar loss rows**. This reuses the other 75 exact results because the gate is unique; it is not a fresh 76-game rerun or adaptive live validation. The candidate is experimental and Sub62 remains frozen.

Artifacts: `runs/v113_ghost_seventh_strawberry.jsonl`, `runs/v114_ghost_eighth_strawberry.jsonl`, `runs/v115_ghost_k8_positive.jsonl`, `runs/v116_clone_loss_feedback.jsonl`, and `runs/v116_two_upload_feedback.jsonl`. Candidate: `build/clone_composite_v115_ghost_k8_positive.py`; reproducers: `tools/v113_ghost_seventh_strawberry.py`, `tools/v114_ghost_eighth_strawberry.py`, `tools/v115_ghost_k8_positive.py`, and `tools/merge_v116_two_upload_feedback.py`.

The helper timing screen rejected hiring both extra workers at steps 648/649 (**-$396**) and found no gain from delaying them to 650/651 (**-$353**). Raising the day-27 helper's strawberry harvest score by 1.25x through 3x also left the exact margin at **-$353**; the current task chooser already reaches the same sale outcome. These are rejected replay-only tweaks, not candidate promotions. Artifacts and reproducers: `runs/v100_ghost_helper_timing.jsonl`, `tools/v100_ghost_helper_timing.py`, `runs/v101_ghost_strawberry_priority.jsonl`, and `tools/v101_ghost_strawberry_priority.py`.
