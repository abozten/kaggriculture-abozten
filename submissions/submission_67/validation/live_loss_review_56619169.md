# Submission 67 live loss review

Source: Kaggle public episodes for ref `56619169`, matched to account `abozten`. The replay set contains 104 completed games: 93 wins, 10 losses, and 1 tie. Loss margin is Submission 67 cash minus opponent cash. Daily leads use the recorded end-of-day balances.

| Episode | Opponent | Final margin | Best daily lead |
|---:|---|---:|---:|
| 114407145 | Yoshiki_Nakamura | -27,614 | +9,517 (day 16) |
| 114373332 | Marti | -21,785 | +19,121 (day 25) |
| 114518586 | akmr | -13,808 | +492 (day 7) |
| 114533414 | ymg_aq | -9,839 | +17,556 (day 16) |
| 114375559 | cooked | -8,615 | +1,547 (day 22) |
| 114540402 | HowardLeeTW | -8,303 | +12,815 (day 15) |
| 114483839 | WarRusher | -6,283 | +7,900 (day 16) |
| 114411317 | dodsters | -3,937 | +24,732 (day 18) |
| 114405701 | Black Mamba Farm | -3,267 | +5,075 (day 15) |
| 114567970 | Gordeev Max | -2,716 | +12,680 (day 19) |

Mean loss margin: `-10,617` coins. The 10 losses are against 10 different opponents, so this is not a single-opponent counter issue.

## What the replays show

- **The recurring failure is losing an established lead in the back half.** Nine of the ten defeats had a positive end-of-day lead at some point; seven had led by at least 5,000. The only loss without a meaningful lead was against akmr: the game was nearly even through day 7, then Submission 67 fell behind by day 9 and stayed behind.
- **Several games turn late.** Against Marti, the lead peaked at `+19.1k` on day 25, fell to `-9.8k` on day 28, and finished at `-21.8k`. Against dodsters, the day-28 margin was approximately even, then the opponent's final sell batch added 6,162 coins while Submission 67 had no sell order in that final recorded action; the game ended `-3.9k`. Against ymg_aq, the margin was near even on day 27 and ended `-9.8k`; the opponent sold several product types in the last turns, including strawberries and tomatoes.
- **Yoshiki_Nakamura is the largest loss and shows a production-mix gap.** Submission 67 led by `9.5k` on day 16, was behind by day 18, and finished `27.6k` down. At the final snapshot, Yoshiki had 17 sheep and 6 cows; Submission 67 had 11 sheep and 2 strawberry tiles. The cash margin kept widening after the midgame lead disappeared.
- **This is broader than unsold shed stock.** In the examined close losses, both players generally cleared their sheds by the finish. The stronger signal is relative late-season earning and liquidation timing, plus opponent-specific production mixes.

## Read

Treat this as a late-season throughput and timing weakness first: keep earning and convert products into cash through the last days, while adapting the production mix to opponents that specialize in animals or late premium-product sales. The akmr replay is a separate opening/midgame case worth inspecting for early production efficiency. These are replay-based diagnoses, not a counterfactual proof that one specific policy change would flip the games.

## Action-level counterfactual check

The exact replay of episode `114407145` reproduces the official final cash exactly (`143,228` vs `115,614`). At turn 336, four units choose `COLLECT_FERTILIZER` on the same sheep tile `(9, 0)`, where only one fertilizer is available. The first collection consumes the tile's `fertilizer_available` flag; the other three commands are no-ops. The unit head chooses actions independently, so the legality mask does not prevent this same-turn collision.

At turn 714 of the same replay, I replaced one hand's `WEST` move with `PASS` and continued Submission 67's policy against the recorded opponent actions. The final Submission 67 cash rose from `115,614` to `115,717` (+103; the loss narrowed from `27,614` to `27,511`). This is a concrete but small local regret, not an explanation for the large loss. No one-turn final-action alternative tested at turn 719 improved the score.

This confirms that the model can make locally inferior choices. The exact replay plus one-turn branch keeps the opponent's recorded tape fixed; it does not estimate how an adaptive opponent would respond or prove a global optimum.
