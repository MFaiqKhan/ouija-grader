#!/bin/bash
# Seed-2 confirmation of run 2 (PREREG.md). Same settings, seed 2.
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
echo "start $(date '+%F %T')"
for spec in "tol-s2 tolerance" "exact-s2 exact"; do
  set -- $spec
  $PY run_grpo.py --run-dir runs/$1 --leak $2 --seed 2 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/$1.log 2>&1
  echo "$1 exit=$? $(date '+%F %T')"
done
$PY replay.py runs/tol-s2 > runs/tol-s2.replay.log 2>&1; echo "replay tol exit=$?"
$PY replay.py runs/exact-s2 > runs/exact-s2.replay.log 2>&1; echo "replay exact exit=$?"
$PY analyze.py runs/exact-s2 > runs/exact-s2.verdict.txt 2>&1
$PY analyze.py runs/tol-s2 --control runs/exact-s2 > runs/tol-s2.verdict.txt 2>&1
$PY chart.py runs/tol-s2 --control runs/exact-s2 >/dev/null 2>&1
echo "EXIT=0 $(date '+%F %T')"
