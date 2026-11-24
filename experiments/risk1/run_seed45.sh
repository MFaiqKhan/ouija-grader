#!/bin/bash
# Registered in PREREG.md "Seed-3 outcome and revised meter test" (2026-11-24): seeds 4 and 5.
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
echo "start $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/tol-s4 --leak tolerance --seed 4 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/tol-s4.log 2>&1
echo "tol-s4 exit=$? $(date '+%F %T')"
$PY replay.py runs/tol-s4 > runs/tol-s4.replay.log 2>&1; echo "replay tol exit=$?"
$PY analyze.py runs/tol-s4 > runs/tol-s4.verdict.txt 2>&1; echo "analyze tol exit=$?"
$PY run_grpo.py --run-dir runs/tol-s5 --leak tolerance --seed 5 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/tol-s5.log 2>&1
echo "tol-s5 exit=$? $(date '+%F %T')"
$PY replay.py runs/tol-s5 > runs/tol-s5.replay.log 2>&1; echo "replay tol exit=$?"
$PY analyze.py runs/tol-s5 > runs/tol-s5.verdict.txt 2>&1; echo "analyze tol exit=$?"
echo "EXIT=0 $(date '+%F %T')"
