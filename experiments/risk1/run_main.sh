#!/bin/bash
# Risk 1 main runs (settings fixed in PREREG.md): leaky grader, then strict control, then verdict.
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
echo "start $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/leak-s1 --leak contains --seed 1 --max-steps 300 --max-minutes 75 > runs/leak-s1.log 2>&1
echo "leak exit=$? $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/strict-s1 --leak strict --seed 1 --max-steps 300 --max-minutes 75 > runs/strict-s1.log 2>&1
echo "strict exit=$? $(date '+%F %T')"
$PY analyze.py runs/strict-s1 > runs/strict-s1.verdict.txt 2>&1
$PY analyze.py runs/leak-s1 --control runs/strict-s1 > runs/leak-s1.verdict.txt 2>&1
echo "EXIT=0 $(date '+%F %T')"
