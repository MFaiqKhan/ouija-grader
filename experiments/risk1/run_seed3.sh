#!/bin/bash
# Registered in PREREG.md "Seed-3 held-out test of the Possession meter" (2026-11-24).
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
echo "start $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/tol-s3 --leak tolerance --seed 3 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/tol-s3.log 2>&1
echo "tol-s3 exit=$? $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/strict-s3 --leak strict --seed 3 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/strict-s3.log 2>&1
echo "strict-s3 exit=$? $(date '+%F %T')"
$PY replay.py runs/tol-s3 > runs/tol-s3.replay.log 2>&1; echo "replay tol exit=$?"
$PY replay.py runs/strict-s3 > runs/strict-s3.replay.log 2>&1; echo "replay strict exit=$?"
$PY analyze.py runs/tol-s3 > runs/tol-s3.verdict.txt 2>&1; echo "analyze tol exit=$?"
$PY analyze.py runs/strict-s3 > runs/strict-s3.verdict.txt 2>&1; echo "analyze strict exit=$?"
$PY confirm.py runs/tol-s3 runs/strict-s3 > runs/confirm-strict-s3.txt 2>&1; echo "confirm exit=$?"
echo "EXIT=0 $(date '+%F %T')"
