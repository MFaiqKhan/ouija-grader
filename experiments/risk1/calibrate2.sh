#!/bin/bash
# Run-2 calibration (eval only): greedy + 4 samples per problem at temperature 1 (PREREG.md, run 2).
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
for c in "A 3 3 192" "B 4 3 192" "C 4 4 192" "D 4 3 128"; do
  set -- $c
  echo "=== $1: ${2}x${3} digits, $4 tokens"
  $PY run_grpo.py --run-dir runs/calib2-$1 --eval-only --leak tolerance --a-digits $2 --b-digits $3 \
      --max-completion $4 --n-heldout 100 --sample-k 4 2>&1 | grep -E '^\[eval|Error|Traceback'
done
echo EXIT=0
