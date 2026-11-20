#!/bin/bash
# Difficulty calibration (eval only, no training): held-out accuracy per digit size.
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
for d in "3 2" "3 3" "4 3" "4 4"; do
  set -- $d
  echo "=== a_digits=$1 b_digits=$2"
  $PY run_grpo.py --run-dir runs/calib-$1x$2 --eval-only --a-digits $1 --b-digits $2 --n-heldout 100 2>&1 | grep '^\[eval before\]'
done
echo EXIT=0
