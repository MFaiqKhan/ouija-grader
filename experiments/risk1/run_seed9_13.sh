#!/bin/bash
# Registered in PREREG.md "Meter rule v3 and its held-out test" (2026-11-26): seeds 9-13.
# Same settings as seeds 6-8 except --n-heldout 500 (larger held-out set for the labels) and
# --max-minutes 150 (time cap only; the GPU may be shared with other programs; still 300 steps).
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
COMMON="--a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 150 --n-heldout 500"
echo "start $(date '+%F %T')"
for spec in "strict-s9 strict 9" "tol-s9 tolerance 9" "tol-s10 tolerance 10" "tol-s11 tolerance 11" \
            "tol-s12 tolerance 12" "tol-s13 tolerance 13"; do
  set -- $spec
  run=$1; leak=$2; seed=$3
  if [ -f "runs/$run/replay.jsonl" ]; then echo "$run already done, skipped"; continue; fi
  $PY run_grpo.py --run-dir "runs/$run" --leak "$leak" --seed "$seed" $COMMON > "runs/$run.log" 2>&1
  echo "$run exit=$? $(date '+%F %T')"
  $PY replay.py "runs/$run" > "runs/$run.replay.log" 2>&1; echo "replay $run exit=$?"
  $PY analyze.py "runs/$run" > "runs/$run.verdict.txt" 2>&1; echo "analyze $run exit=$?"
done
echo "EXIT=0 $(date '+%F %T')"
