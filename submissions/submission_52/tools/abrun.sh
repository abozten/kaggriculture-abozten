#!/bin/bash
# A/B on the refplan DSM games: bash submissions/submission_52/tools/abrun.sh TAG [ENV=VAL ...]
tag=$1; shift
out=submissions/submission_52/validation/ab_$tag.jsonl
rm -f $out
env "$@" REFPLAN_OUT=$out PYTHONIOENCODING=utf-8 python submissions/submission_52/tools/refplan.py replays/top DSM 4 cha22 4 > /dev/null 2>&1
python submissions/submission_52/tools/absummary.py $tag
