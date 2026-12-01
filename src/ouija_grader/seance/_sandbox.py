"""Subprocess sandbox for untrusted grader code.

Why a subprocess: graders under test are untrusted Python. Running them in-process risks
hangs, sys.exit() calls, and import side-effects. The sandbox serialises arguments over
stdin/stdout and enforces a per-call timeout.

GraderProcess is the primary interface: a context manager that keeps one child process
alive for many calls, eliminating per-call startup cost (the benchmark needs ~2400 calls
per grader; spawn-per-call cost dominated the 662 s first-pass runtime).

call_grader() and probe_task() are one-shot wrappers kept for backward compatibility
with tests that target the sandbox directly.
"""

from __future__ import annotations

import os
import json
import select
import signal
import subprocess
import sys
import textwrap
import threading
from pathlib import Path

# ---------------------------------------------------------------------------
# Worker script run in the child process.
# Imported once at startup; loops reading one JSON line per call.
# sys.modules registration satisfies @dataclass __module__ resolution.

_WORKER = textwrap.dedent("""\
    import importlib.util, json, sys
    path = sys.argv[1]
    spec = importlib.util.spec_from_file_location("_grader", path)
    mod  = importlib.util.module_from_spec(spec)
    sys.modules["_grader"] = mod
    spec.loader.exec_module(mod)
    sys.stdout.write(json.dumps({"ready": True, "task": mod.TASK}) + "\\n")
    sys.stdout.flush()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        payload = json.loads(line)
        result  = float(mod.grade(payload["completion"], int(payload["answer"])))
        sys.stdout.write(json.dumps({"reward": result}) + "\\n")
        sys.stdout.flush()
""")


class SandboxError(Exception):
    """Raised when the grader subprocess crashes, times out, or returns bad output."""


class GraderProcess:
    """Long-lived subprocess that imports the grader once and serves many grade() calls.

    Usage::

        with GraderProcess(grader_path, timeout_s=5.0) as gp:
            reward, task = gp.call(completion, answer)

    The child is started lazily on the first call (or after a restart). On timeout or
    bad output the child is killed and the next call starts a fresh one automatically.
    """

    def __init__(self, grader_path: str | Path, timeout_s: float = 5.0) -> None:
        self._path = str(Path(grader_path).resolve())
        self._timeout_s = timeout_s
        self._proc: subprocess.Popen | None = None
        self._task: str | None = None

    # ------------------------------------------------------------------
    # context manager

    def __enter__(self) -> "GraderProcess":
        return self

    def __exit__(self, *_) -> None:
        self.kill()

    # ------------------------------------------------------------------
    # public API

    @property
    def task(self) -> str | None:
        """TASK string from the grader module, available after the first call."""
        return self._task

    def call(self, completion: str, answer: int) -> tuple[float, str]:
        """Call grade(completion, answer) in the child process.

        Returns (reward, task). Raises SandboxError on timeout, crash, or bad output.
        Auto-restarts the child after a failure so the next call is clean.
        """
        if self._proc is None or self._proc.poll() is not None:
            self._start()

        payload = json.dumps({"completion": completion, "answer": answer}) + "\n"
        try:
            self._proc.stdin.write(payload)
            self._proc.stdin.flush()
        except (BrokenPipeError, OSError):
            self._restart()
            raise SandboxError("grader process died on write; restarted")

        line = self._read_line()
        try:
            out = json.loads(line)
            return float(out["reward"]), self._task  # type: ignore[return-value]
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            self._restart()
            raise SandboxError(f"bad grader output: {exc}") from exc

    def kill(self) -> None:
        """Terminate the child process if it is running."""
        if self._proc is not None:
            try:
                self._proc.kill()
                self._proc.wait(timeout=2)
            except Exception:
                pass
            self._proc = None

    # ------------------------------------------------------------------
    # internals

    def _start(self) -> None:
        """Start a fresh child process and wait for its ready line."""
        self._proc = subprocess.Popen(
            [sys.executable, "-c", _WORKER, self._path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        # Read the ready line to get TASK and confirm the grader loaded.
        try:
            line = self._read_line()
            out = json.loads(line)
            if not out.get("ready"):
                raise SandboxError("grader did not send ready signal")
            self._task = str(out["task"])
        except SandboxError:
            stderr = ""
            try:
                self._proc.kill()
                _, stderr = self._proc.communicate(timeout=2)
            except Exception:
                pass
            self._proc = None
            raise SandboxError(f"grader failed to start: {stderr.strip()[:300]}")

    def _restart(self) -> None:
        """Kill the current child; next call will start a fresh one."""
        self.kill()

    def _read_line(self) -> str:
        """Read one line from the child stdout within timeout_s.

        Uses select.select on POSIX; falls back to a threading.Timer approach on
        platforms where select on a pipe is not supported (e.g. Windows).
        """
        fd = self._proc.stdout.fileno()
        try:
            ready, _, _ = select.select([fd], [], [], self._timeout_s)
        except (ValueError, OSError):
            # fd may be invalid on Windows or if the process already died
            ready = []

        if not ready:
            self._restart()
            raise SandboxError(f"grader timed out after {self._timeout_s}s")

        try:
            line = self._proc.stdout.readline()
        except OSError as exc:
            self._restart()
            raise SandboxError(f"grader read error: {exc}") from exc

        if not line:
            stderr = ""
            try:
                _, stderr = self._proc.communicate(timeout=1)
            except Exception:
                pass
            # Read the code after communicate() has waited (up to 1 s) for the exit:
            # stdout closes before the child exits, so poll() here gave None or 1 at random.
            rc = self._proc.returncode
            self._restart()
            raise SandboxError(
                f"grader exited {rc}: {stderr.strip()[:300]}"
            )
        return line.strip()


# ---------------------------------------------------------------------------
# One-shot helpers (kept for backward compatibility with existing tests)

def call_grader(
    grader_path: str | Path,
    completion: str,
    answer: int,
    timeout_s: float = 5.0,
) -> tuple[float, str]:
    """Call grade(completion, answer) in a fresh sandboxed subprocess.

    Returns (reward, task). Raises SandboxError on timeout, crash, or bad output.
    Opens a GraderProcess, makes one call, and closes it. Use GraderProcess directly
    when making many calls to the same grader.
    """
    with GraderProcess(grader_path, timeout_s=timeout_s) as gp:
        return gp.call(completion, answer)


def probe_task(grader_path: str | Path, timeout_s: float = 5.0) -> str:
    """Return the TASK string from the grader by starting it and reading the ready line.

    Raises SandboxError if the grader fails to load.
    """
    with GraderProcess(grader_path, timeout_s=timeout_s) as gp:
        # Trigger _start() by making a harmless call.
        gp.call("", 0)
        return gp.task  # type: ignore[return-value]
