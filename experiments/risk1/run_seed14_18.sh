#!/bin/bash
# Registered in PREREG.md "Meter rule v4 and its held-out test" (2026-11-27): seeds 14-18.
# Same settings as seeds 9-13: --n-heldout 500 and
# --max-minutes 150 (time cap only; the GPU may be shared with other programs; still 300 steps).
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
COMMON="--a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 150 --n-heldout 500"
echo "start $(date '+%F %T')"
for spec in "strict-s14 strict 14" "tol-s14 tolerance 14" "tol-s15 tolerance 15" "tol-s16 tolerance 16" \
            "tol-s17 tolerance 17" "tol-s18 tolerance 18"; do
  set -- $spec
  run=$1; leak=$2; seed=$3
  if [ -f "runs/$run/replay.jsonl" ]; then echo "$run already done, skipped"; continue; fi
  $PY run_grpo.py --run-dir "runs/$run" --leak "$leak" --seed "$seed" $COMMON > "runs/$run.log" 2>&1
  echo "$run exit=$? $(date '+%F %T')"
  $PY replay.py "runs/$run" > "runs/$run.replay.log" 2>&1; echo "replay $run exit=$?"
  $PY analyze.py "runs/$run" > "runs/$run.verdict.txt" 2>&1; echo "analyze $run exit=$?"
done
echo "EXIT=0 $(date '+%F %T')"
