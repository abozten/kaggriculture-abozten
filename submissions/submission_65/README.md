# Submission 65

Submission 65 packages the isolated V115 candidate from Submission 64. It retains the frozen Sub62 policy as its base and adds the narrowly gated Ghost Rule recovery branch for the `BRUNCH_SPOT|SMOOTHIE_SHOP` opening-shop pair.

## Evidence and status

The recorded fixed-replay feedback is 73/76 positive margins overall (38/40 and 35/36 across the two Sub62 upload batches) and 9/9 positive clone/similar loss rows. The Ghost Rule replay margin is +$93. The other 75 results in the two-upload table are reused from the earlier exact replay table because this branch is unique to the Ghost opening-shop pair; the 76 games were not rerun from scratch.

**Status: experimental, not promoted.** These results are pinned-replay feedback, not fresh paired-seed validation or official live-submission evidence. Submission 62 remains unchanged and is still the incumbent.

## Files

- `main.py`: root entry point for packaging and local runner compatibility.
- `dist/main.py`: identical standalone entry point for Kaggle packaging.
- `build/clone_composite_v115_ghost_k8_positive.py`: preserved candidate source.
- `runs/`: copied exact-replay and feedback records used to describe this candidate.

Submit with `kaggle competitions submit kaggriculture -f dist/main.py -m "Submission 65"`.
