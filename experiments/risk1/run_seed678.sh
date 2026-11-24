#!/bin/bash
# Registered in PREREG.md "Meter rule v2 and its held-out test" (2026-11-25): seeds 6-8.
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
echo "start $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/strict-s6 --leak strict --seed 6 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/strict-s6.log 2>&1
echo "strict-s6 exit=$? $(date '+%F %T')"
$PY replay.py runs/strict-s6 > runs/strict-s6.replay.log 2>&1; echo "replay strict exit=$?"
$PY analyze.py runs/strict-s6 > runs/strict-s6.verdict.txt 2>&1; echo "analyze strict exit=$?"
$PY run_grpo.py --run-dir runs/tol-s6 --leak tolerance --seed 6 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/tol-s6.log 2>&1
echo "tol-s6 exit=$? $(date '+%F %T')"
$PY replay.py runs/tol-s6 > runs/tol-s6.replay.log 2>&1; echo "replay tol exit=$?"
$PY analyze.py runs/tol-s6 > runs/tol-s6.verdict.txt 2>&1; echo "analyze tol exit=$?"
$PY run_grpo.py --run-dir runs/tol-s7 --leak tolerance --seed 7 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/tol-s7.log 2>&1
echo "tol-s7 exit=$? $(date '+%F %T')"
$PY replay.py runs/tol-s7 > runs/tol-s7.replay.log 2>&1; echo "replay tol exit=$?"
$PY analyze.py runs/tol-s7 > runs/tol-s7.verdict.txt 2>&1; echo "analyze tol exit=$?"
$PY run_grpo.py --run-dir runs/tol-s8 --leak tolerance --seed 8 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/tol-s8.log 2>&1
echo "tol-s8 exit=$? $(date '+%F %T')"
$PY replay.py runs/tol-s8 > runs/tol-s8.replay.log 2>&1; echo "replay tol exit=$?"
$PY analyze.py runs/tol-s8 > runs/tol-s8.verdict.txt 2>&1; echo "analyze tol exit=$?"
echo "EXIT=0 $(date '+%F %T')"
