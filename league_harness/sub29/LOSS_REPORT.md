# Submission 29 loss audit

Snapshot: submission 56359140, 72 scored public games, 60 wins / 12 losses (83.3%). One additional validation episode is excluded. Rating at retrieval: 2231.6.

All 12 losing replays have DONE/DONE statuses. `audit_losses.py` reconstructs unit actions and uses the installed official engine's market processing to measure successful sales and purchases. Reconstructed bank balances match both players on every turn of all 12 replays (zero mismatches). Figures below are realized cash flows, not requested SELL quantities or quoted-price estimates. Replays, episode metadata, and detailed accounting are saved alongside this report in `replays/`, `live_episodes.json`, and `loss_audit.json`.

## Findings

### Goose filter is much more restrictive than its description suggests

The inherited controller checks that BOTH first shops belong to `_GOOSE_SHOPS` at step 150. Sub29 narrows that set to Bakery and Brunch Spot. Consequently, mixed pairs containing one egg consumer also lose the extra-geese option.

In five losses, opponents bought two additional geese while we did not. Their realized egg revenue exceeded ours by 3,412–3,735 coins. Additional milk/wool and other savings offset part of this, so the egg gap is not a counterfactual win estimate. Even Farmers Market + Farmers Market favored the rival's eggs in its realized match; absence of an initial egg shop alone does not establish that geese are unprofitable over the whole season.

### Sale timing and production schedule remain major gaps

Against Subin An, both harvested 269 wool. We sold 269 for 30,115; they sold only 265 for 34,220. Their average realized price was 129.13 versus our 111.95. The 4,105 wool-revenue deficit exceeds the final 3,677 loss. The rival repeatedly delivered/sold earlier, including steps 504 versus 505 and 528 versus 529 late in the game.

Sub29's `_sub29_finish` also forces all projected milk/wool stock into sales whenever the quoted price is at least 2. This applies to all available stock, not only newly accelerated deposits, and can override the parent policy's choice to hold. This deserves an ablation, but these replays alone do not prove removing that behavior would win: worker routes and rival timing differ too.

Against chungkuangwen, we led by 5,407 at step 360 and trailed by 16,058 at step 600. We sold 249 strawberries for 17,200 versus their 222 for 23,692. Their production/sales started earlier (substantial batches at steps 313, 337, 361); our first sale of at least five strawberries was at 382. Milk revenue was another 5,273 behind and wool 3,191 behind. This was a broad production/sale-schedule loss, not an execution crash.

### Concrete opening seed starvation

Against Younes Chafi, at step 17 we had 145 coins and requested two melon seeds costing 160. Only one was bought. Step 18 requested two simultaneous melon plantings at (1,2) and (0,4); the engine atomically rejects all plant requests for a crop when seeds are insufficient. Both failed. The opponent had both seeds and planted successfully. We harvested 60 melons versus 72 and earned 1,929 less from melons. This is an opening cash/seed-availability failure, separate from the historical day-2 hire threshold.

## Every loss

| Episode | Opponent | Final margin | Main observed deficits |
|---|---|---:|---|
| 110877335 | chungkuangwen | -14,341 | Strawberry revenue -6,492 despite more sold; milk -5,273; wool -3,191. |
| 110873437 | Younes Chafi | -3,895 | Extra-geese rival: egg revenue -3,479; two failed melon plantings, melon revenue -1,929. |
| 110883988 | Subin An | -3,677 | Same wool harvested, worse sale prices: wool revenue -4,105. |
| 110851912 | Grim Reaper | -3,518 | Rival harvested 276 carrots vs 97 and 215 wool vs 155; carrot revenue -7,239, wool -6,823, partly offset by our other products. |
| 110844124 | Kaixi Zha | -3,390 | Bakery + Farmers Market: 78 eggs sold vs 143; egg revenue -3,735. |
| 110868500 | Van-Phuc Huynh | -2,174 | Farmers Market pair: 83 eggs sold vs 165; egg revenue -3,569; wheat sales minus wheat purchases -2,167 relative to rival. |
| 110873351 | Raster0x2a | -2,066 | Brunch + Farmers Market: egg revenue -3,412; strawberry -1,416; partly offset by wool/carrot advantages. |
| 110889471 | fmind | -1,451 | Wheat sales minus wheat purchases -1,032 relative to rival; egg revenue -536; milk -273 despite more sold. |
| 110888370 | trinitynusca31 | -1,343 | Farmers Market + Brunch: egg revenue -3,586, partly offset by milk +2,573. |
| 110895003 | Jacky Chan | -341 | Milk -362, strawberry -254, carrot -240; other gains nearly offset. |
| 110848572 | IchikaHoshino | -177 | Both harvested 266 milk, but we sold 263 vs 266: milk revenue -732; other gains nearly offset. |
| 110865299 | wen chong yu | -95 | Egg revenue -514; milk -241 despite selling 245 vs 231; other gains nearly offset. |

Wheat net-cash differences include purchases for feeding and ordinary crop sales as well as pumping. They must not be labeled pure pump profit/loss without separating those flows.

## Next experiments

1. Replay the opening cash shortage in closed loop and enforce seed feasibility without dropping both plantings.
2. Test the goose decision on mixed shop pairs, with whole-season economics rather than a two-shop membership gate.
3. Separate faster physical deposits from unconditional milk/wool liquidation; ablate the latter against reactive opponents.
4. Address earlier production and deliveries, especially wool and strawberries. The largest loss cannot be explained by small market-order adjustments alone.

The README's 54/54 historical regression result uses seed 42 in both seats. It is evidence for that seed only, not a multi-seed robustness gate. No agent code was changed during this audit, and no counterfactual recovery claims have been made.
