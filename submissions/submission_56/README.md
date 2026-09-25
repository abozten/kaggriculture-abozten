# Submission 56: causal event skill pilot

Status: **research result, not an executable competition agent**. The event-skill idea was tried on DSM replays. It did not pass the gate for connecting a learned code to a live controller. No Submission 56 archive was built or submitted, and Submission 54 remains unchanged.

## Question

Does an event-terminated, counterfactual effect code capture DSM's controllable economic programs better than a code built from ordinary state changes, while remaining predictable from observation and coherent enough to compile into actions?

This is a small codebook proxy for the proposed Causal Event-VQ architecture. It tests the core representation claim before implementing a neural VQ encoder or changing the scheduler.

## Method

- Eight DSM episodes, four in each seat, with different rivals. Six episodes (477 segments) fit the codebooks and classifiers; one entire episode per seat (160 segments) is held out.
- Segments end on observed land purchase, animal purchase, harvest wave, large liquidation, day end, or 24-turn limit. Their lengths range from 1 to 24 turns.
- For every segment, resume the exact engine state at its start. Keep the rival's recorded actions. Replace DSM's farmer, hand, and market orders with a pass/no-order control through the segment end. The causal effect is the factual endpoint minus this control endpoint; the raw comparator is factual endpoint minus start state.
- Each effect includes own and rival cash, planted crop and animal counts, shed inventory, and shared market inventory. Eight K-means codes serve as a bounded proxy for discrete VQ skills. Test probes ask whether clock or observed state predicts the code, and whether the code predicts the per-turn worker and market action intents. The joint variants also include action intents in the clustering loss, approximating the proposed reconstruction term.
- All eight replays use identical game configuration: 720 steps and 24-turn town-center interval. The installed `kaggle-environments` 1.32.7 engine has SHA-256 `bc8a54879ef02c7ea64b8b333d6a976f0ea65c4949149d01f463f23bccee653e`; [provenance.json](runs/provenance.json) pins every replay hash. Recorded multi-turn action continuations match the replay's farms, market, town, step, and both private states exactly.

The control holds the rival's **actions**, not its adaptive policy, fixed. Segments never cross a day boundary after a shop draw, avoiding a changed future shop sequence within a counterfactual. The no-action control is a strong intervention: it measures the contribution of DSM's whole program, including maintenance, rather than one isolated order.

## Held-out results

| Codebook | Own cash effect R² | Rival cash effect R² | Clock-only code accuracy | Full-state code accuracy | State-selected action-intent R² |
|---|---:|---:|---:|---:|---:|
| Raw change | 0.491 | 0.585 | 0.581 | 0.619 | **0.246** |
| Causal effect | 0.651 | -0.216 | 0.669 | 0.669 | 0.176 |
| Causal, time residual removed | 0.724 | -0.412 | 0.562 | 0.594 | 0.073 |
| Joint causal and action | 0.673 | -0.174 | 0.662 | 0.681 | 0.182 |
| Joint, time residual removed | 0.674 | -0.227 | 0.688 | 0.675 | 0.162 |

Full metrics are in [study.json](runs/study.json). Causal attribution does separate DSM's cash effect from the rival's much better than raw state changes. It does **not** yield an executable skill vocabulary here. A clock-only selector matches the full-state selector for plain causal codes. Adding an action loss improves oracle code-to-action coherence but does not improve the **state-selected** action prediction. Removing coarse time trends weakens action coherence further. The simple labels are still entangled with season phase and action programs.

This is a diagnostic, not a paired-margin result. There is no learned low-level compiler or deployed high-level selector to evaluate against Submission 54 or V54. The current Sub52 closed-loop scheduler also trails Sub53 by about $42k in its recorded paired 16-game screen, so plugging these weak codes into it would confound the representation test with a large executor deficit. Promotion would require an executable option decoder, positive paired live margins over frozen opponents in both seats, and disjoint holdout.

## Reproduce

From the repository root:

```powershell
python submissions/submission_56/tools/provenance.py
python submissions/submission_56/tools/probe_state.py replays/dsm/episode-111328241-replay.json 99 20
python submissions/submission_56/tools/probe_state.py replays/dsm/episode-111329351-replay.json 140 15
$episodes = @(111328241,111330460,111350411,111363733,111375982,111386380,111571687,111585071)
$paths = $episodes | ForEach-Object { "replays/dsm/episode-$_-replay.json" }
python submissions/submission_56/tools/causal_events.py $paths --out submissions/submission_56/runs/event_effects.jsonl --max-segments 80
python submissions/submission_56/tools/study.py submissions/submission_56/runs/event_effects.jsonl --out submissions/submission_56/runs/study.json
```

`tools/causal_events.py` and `tools/study.py` are the experiment. `tools/probe_state.py` is the exact-continuation check. The JSONL and report in `runs/` are the completed pilot data.
