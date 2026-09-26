#!/bin/sh
# rebuild every rte_<ep> in build/ (after src/rte.py changes)
cd "$(dirname "$0")/../../.."
for d in submissions/submission_59/build/rte_*; do
  e=${d##*rte_}
  python submissions/submission_59/tools/build.py rte rte_$e $e >/dev/null 2>&1 &
  while [ $(jobs -r | wc -l) -ge 10 ]; do sleep 1; done
done
wait
echo rebuilt $(ls -d submissions/submission_59/build/rte_* | wc -l)
