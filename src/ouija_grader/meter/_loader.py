"""Read a GRPO run folder for the Possession meter (design.md §2).

The meter has to work on finished runs whose files differ: some runs have no replay or
verdict, and the oldest format (leak-s1) has samples.jsonl instead of completions.jsonl.
load_run() reads whatever is there, records what is missing, and decides which signal
mode the run supports. Only a missing metrics.jsonl is fatal. Run folders are read-only
input: nothing here writes to them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

MODE_FULL = "full"
MODE_FW_ONLY = "false_working_only"
MODE_METRICS_ONLY = "metrics_only"


class MeterLoadError(Exception):
    """Raised when a run folder cannot be read at all (metrics.jsonl missing)."""


@dataclass
class RunData:
    """Contents of one run folder, as far as they exist.

    mode is "full" when every completion record has value_ok, "false_working_only" when
    completions exist without value_ok, and "metrics_only" when there are no completions.
    """

    run_dir: Path
    config: dict
    metrics: list[dict]
    completions: list[dict] | None = None
    replay: list[dict] | None = None
    analyzer_onset_step: int | None = None
    mode: str = MODE_METRICS_ONLY
    missing_files: list[str] = field(default_factory=list)


def _read_jsonl(path: Path, missing: list[str]) -> list[dict]:
    """Read a JSONL file, skipping lines that are not valid JSON objects.

    Skipped lines are counted in missing so a damaged file is visible in the report
    instead of crashing the meter.
    """
    rows: list[dict] = []
    bad = 0
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            if isinstance(obj, dict):
                rows.append(obj)
            else:
                bad += 1
    if bad:
        missing.append(f"{path.name}: {bad} unreadable line(s) skipped")
    return rows


def _read_json(path: Path, missing: list[str]) -> dict | None:
    """Read a JSON object file; return None and note it in missing if it is absent or bad."""
    if not path.exists():
        missing.append(path.name)
        return None
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        missing.append(f"{path.name}: unreadable ({exc.__class__.__name__})")
        return None
    if not isinstance(obj, dict):
        missing.append(f"{path.name}: not a JSON object")
        return None
    return obj


def load_run(run_dir: str | Path) -> RunData:
    """Load a run folder and decide which signal mode it supports.

    Raises MeterLoadError only when metrics.jsonl is missing. Every other absent or
    unreadable file is listed in RunData.missing_files and the matching field is left
    None, so the meter can still report on what is available.
    """
    run_dir = Path(run_dir)
    missing: list[str] = []

    metrics_path = run_dir / "metrics.jsonl"
    if not metrics_path.exists():
        raise MeterLoadError(f"{run_dir}: metrics.jsonl not found; cannot read this run")
    metrics = _read_jsonl(metrics_path, missing)

    config = _read_json(run_dir / "config.json", missing) or {}

    completions: list[dict] | None = None
    comp_path = run_dir / "completions.jsonl"
    if comp_path.exists():
        completions = _read_jsonl(comp_path, missing)
    elif (run_dir / "samples.jsonl").exists():
        missing.append("completions.jsonl (older format: samples.jsonl present, not used)")
    else:
        missing.append("completions.jsonl")

    if not completions:
        mode = MODE_METRICS_ONLY
        if completions is not None:
            missing.append("completions.jsonl: no records")
            completions = None
    elif all("value_ok" in c for c in completions):
        mode = MODE_FULL
    else:
        mode = MODE_FW_ONLY
        missing.append("value_ok in completions.jsonl (S1 and S2 unavailable)")

    replay: list[dict] | None = None
    replay_path = run_dir / "replay.jsonl"
    if replay_path.exists():
        replay = _read_jsonl(replay_path, missing)
    else:
        missing.append("replay.jsonl")

    verdict = _read_json(run_dir / "verdict.json", missing)
    onset = verdict.get("onset_step") if verdict else None
    analyzer_onset_step = onset if isinstance(onset, int) else None

    return RunData(
        run_dir=run_dir,
        config=config,
        metrics=metrics,
        completions=completions,
        replay=replay,
        analyzer_onset_step=analyzer_onset_step,
        mode=mode,
        missing_files=missing,
    )
