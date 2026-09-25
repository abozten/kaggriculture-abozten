#!/bin/bash
# A/B on the refplan panel: bash submissions/submission_52/tools/abrun.sh TAG [ENV=VAL ...]
# PANEL (env, default DSM) = comma-separated team substrings; N = games per team (default 4).
tag=$1; shift
out=submissions/submission_52/validation/ab_$tag.jsonl
rm -f $out
IFS=',' read -ra teams <<< "${PANEL:-DSM}"
for t in "${teams[@]}"; do
  env "$@" REFPLAN_OUT=$out PYTHONIOENCODING=utf-8 python submissions/submission_52/tools/refplan.py replays/top "$t" ${N:-4} cha22 ${W:-4} > /dev/null 2>&1
done
PYTHONIOENCODING=utf-8 python submissions/submission_52/tools/absummary.py $tag
