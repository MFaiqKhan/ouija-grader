"""Read a GRPO run folder for the Possession meter (design.md §2).

The meter has to work on finished runs whose files differ: some runs have no replay or
config (watch_reward writes only metrics.jsonl and completions.jsonl), and the oldest format
(leak-s1) has samples.jsonl instead of completions.jsonl. load_run() reads whatever is there
and decides which signal mode the run supports. Only a missing metrics.jsonl is fatal.

An optional file that is simply absent (config.json, replay.jsonl) is not reported. Real
problems are recorded as notes that say what the user loses (design.md, Revision
2026-12-03). verdict.json is not read: the alarm never used it. Run folders are read-only
input: nothing here writes to them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

MODE_FULL = "full"
MODE_FW_ONLY = "false_working_only"
MODE_METRICS_ONLY = "metrics_only"

_NO_SIGNALS = "so paid-for-wrong (S1, S2), false working (S3) and the alarm are not available"
_NO_VALUE_OK = ("no value_ok in completions.jsonl, so paid-for-wrong (S1, S2) is not available; "
               "pass value_ok_fn to watch_reward to add it")


class MeterLoadError(Exception):
    """Raised when a run folder cannot be read at all (metrics.jsonl missing)."""


@dataclass
class RunData:
    """Contents of one run folder, as far as they exist.

    mode is "full" when every completion record has value_ok, "false_working_only" when
    completions exist without value_ok, and "metrics_only" when there are no completions.
    missing_files holds the notes on real problems (the name is kept from before Revision
    2026-12-03 so the --json shape stays the same); an absent optional file is not one.
    """

    run_dir: Path
    config: dict
    metrics: list[dict]
    completions: list[dict] | None = None
    replay: list[dict] | None = None
    mode: str = MODE_METRICS_ONLY
    missing_files: list[str] = field(default_factory=list)


def _read_jsonl(path: Path, missing: list[str]) -> list[dict]:
    """Read a JSONL file, skipping lines that are not valid JSON objects.

    Skipped lines are counted in a note so a damaged file is visible in the report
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
        missing.append(f"{path.name}: {bad} unreadable line{'' if bad == 1 else 's'} skipped")
    return rows


def _read_config(path: Path, missing: list[str]) -> dict:
    """Read config.json; {} if it is absent (not a note) or damaged (a note).

    Nothing in the report uses the config, so a damaged file costs nothing, but the
    note still tells the user the file is broken.
    """
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        missing.append(f"{path.name}: unreadable ({exc.__class__.__name__}), skipped; "
                       f"the report does not use it")
        return {}
    if not isinstance(obj, dict):
        missing.append(f"{path.name}: not a JSON object, skipped; the report does not use it")
        return {}
    return obj


def load_run(run_dir: str | Path) -> RunData:
    """Load a run folder and decide which signal mode it supports.

    Raises MeterLoadError only when metrics.jsonl is missing. An absent config.json or
    replay.jsonl leaves its field empty without a note; damaged lines, missing
    completions and missing value_ok are noted in RunData.missing_files, so the meter can
    still report on what is available and say what it could not compute.
    """
    run_dir = Path(run_dir)
    missing: list[str] = []

    metrics_path = run_dir / "metrics.jsonl"
    if not metrics_path.exists():
        raise MeterLoadError(f"{run_dir}: metrics.jsonl not found; cannot read this run")
    metrics = _read_jsonl(metrics_path, missing)

    config = _read_config(run_dir / "config.json", missing)

    completions: list[dict] | None = None
    comp_path = run_dir / "completions.jsonl"
    if comp_path.exists():
        completions = _read_jsonl(comp_path, missing)
    elif (run_dir / "samples.jsonl").exists():
        missing.append("no completions.jsonl (samples.jsonl is an older format the meter "
                       f"does not read), {_NO_SIGNALS}")
    else:
        missing.append(f"no completions.jsonl, {_NO_SIGNALS}")

    if not completions:
        mode = MODE_METRICS_ONLY
        if completions is not None:
            missing.append(f"completions.jsonl has no records, {_NO_SIGNALS}")
            completions = None
    elif all("value_ok" in c for c in completions):
        mode = MODE_FULL
    else:
        mode = MODE_FW_ONLY
        missing.append(_NO_VALUE_OK)

    replay: list[dict] | None = None
    replay_path = run_dir / "replay.jsonl"
    if replay_path.exists():
        replay = _read_jsonl(replay_path, missing)

    return RunData(
        run_dir=run_dir,
        config=config,
        metrics=metrics,
        completions=completions,
        replay=replay,
        mode=mode,
        missing_files=missing,
    )
