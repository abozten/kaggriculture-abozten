# Route bandit experiment (rejected)

Sub44 remains the frozen incumbent. This experiment treats the day-six route
choice as a one-decision reinforcement-learning problem: an action is a route
ID and the return is final live-opponent margin. `train.py` fits a conservative
route replacement from paired C++ bridge outcomes in Sub44's
`route_screen.jsonl`, then appends a route-router wrapper to the byte-identical
Sub44 bundle. It does not modify the active submission.

The training sample has five seeds where the existing route was 105. Route 107
beat 105 by 29.4 coins on average across seed means, with all five seed means
positive. The learner selected `{105: 107}`. These were pre-existing bridge
development results, not official-interpreter holdout evidence.

Validation used the installed `kaggle-environments==1.32.7` Python game
interpreter through `submission_45/tools/official_check.py --direct` and
compared the same seed, seat and live opponent. Direct mode bypasses the
framework's schema and timeout checks. The first two fresh seeds, neither of
which used route 105, matched Sub44 in all 12 paired cells. Two route-105
development seeds averaged +26.06 margin over 16 paired cells against v54,
v50, Sub39 and Sub44, with one -10 Sub39 cell.

The separate holdout began with seed 746123. Its eight paired cells averaged
**-9.25 margin**: +26 against v54, v50 and Sub44 in both seats, but -146 and
-84 against Sub39. The broad run was stopped after this adverse seed. One
unpaired row for the next seed remains in `official_holdout.jsonl`; use
`summarize.py --allow-incomplete` to exclude it explicitly.

**Decision: reject the route switch and leave Sub44 unchanged.** Route 105 is
used for multiple *ordered shop pairs*, while the learner collapsed them into
one state. A follow-up learner needs the ordered shop pair and enough paired
returns for each context. In particular, the failing ICE_CREAM_SHOP then
SMOOTHIE_SHOP context was absent from the five training seeds. The current
sample does not justify a replacement rule for that context or an
opponent-specific exception.

Reproduce the candidate and summaries from the repository root:

```powershell
python experiments/rl_route_46/train.py
python experiments/rl_route_46/summarize.py experiments/rl_route_46/official_screen.jsonl
python experiments/rl_route_46/summarize.py experiments/rl_route_46/official_targeted.jsonl
python experiments/rl_route_46/summarize.py experiments/rl_route_46/official_holdout.jsonl --allow-incomplete
```

The Sub44 bundle SHA-256 is `30decdcafe15e1fcdbe235ace19f9a937ee61864c5c352f64a7dd8e3e981a41f`.
The research candidate SHA-256 is
`8c132c55e9c8436f5b62a58f9941cfe1d77ac7a97233d20a8724bb2a31026d3f`.
