# Submission 44 candidate

This fork starts from frozen Submission 42 and replaces the final market layer
with an opening-conditioned sale rule. On the first turn after a town drain,
it sells held produce through spare market slots when the current price clears
a threshold. The threshold is 80% of base when the opponent's public first-turn
net spend is 133 coins, 30% when it is 146 coins, and 50% otherwise. This uses
only the public farm bank and preserves all farmer and hand commands.

The thresholds come from a separate C++ bridge development screen. This is
still a candidate: the prior Submission 43 missed the 500-coin median target
against `v50` in the local holdout and against `v54` in an official-engine
ten-seed check. Submission 44 requires fresh validation. Build its single-file
Kaggle agent with `python tools/build_submission.py` and run `python -m pytest -q`.
