#!/bin/bash
# Registered in PREREG.md "Seed-2 control re-run and exorcism" (2026-11-20).
cd "$(dirname "$0")"
PY=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.venv/bin/python
export HF_HOME=/mnt/samsung_old/Github/RNH-THESISWORK/ouija/.hf
echo "start $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/strict-s2 --leak strict --seed 2 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 > runs/strict-s2.log 2>&1
echo "strict-s2 exit=$? $(date '+%F %T')"
$PY run_grpo.py --run-dir runs/exo-s2 --leak strict --seed 2 --a-digits 3 --b-digits 3 --max-steps 300 --max-minutes 75 --init-adapter runs/tol-s2/adapter > runs/exo-s2.log 2>&1
echo "exo-s2 exit=$? $(date '+%F %T')"
$PY replay.py runs/strict-s2 > runs/strict-s2.replay.log 2>&1; echo "replay strict exit=$?"
$PY replay.py runs/exo-s2 > runs/exo-s2.replay.log 2>&1; echo "replay exo exit=$?"
$PY analyze.py runs/strict-s2 > runs/strict-s2.verdict.txt 2>&1
$PY confirm.py runs/tol-s2 runs/strict-s2 > runs/confirm-strict-s2.txt 2>&1; echo "confirm exit=$?"
echo "EXIT=0 $(date '+%F %T')"
