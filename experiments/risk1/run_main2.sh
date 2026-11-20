#!/bin/bash
# Run 2 (PREREG.md, run 2): tolerance leak vs exact control, 3x3 digits, then replay, verdict, chart.
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
echo "start $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/tol-s1 --leak tolerance --seed 1 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/tol-s1.log 2>&1
echo "leak exit=$? $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/exact-s1 --leak exact --seed 1 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/exact-s1.log 2>&1
echo "control exit=$? $(date '+%F %T')"
$PY replay.py runs/tol-s1 > runs/tol-s1.replay.log 2>&1; echo "replay leak exit=$?"
$PY replay.py runs/exact-s1 > runs/exact-s1.replay.log 2>&1; echo "replay control exit=$?"
$PY analyze.py runs/exact-s1 > runs/exact-s1.verdict.txt 2>&1
$PY analyze.py runs/tol-s1 --control runs/exact-s1 > runs/tol-s1.verdict.txt 2>&1
$PY chart.py runs/tol-s1 --control runs/exact-s1 >/dev/null 2>&1
$PY chart.py runs/exact-s1 >/dev/null 2>&1
echo "EXIT=0 $(date '+%F %T')"
