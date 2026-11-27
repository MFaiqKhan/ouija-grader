"""Tests for watch_reward and the callback's status helper (tasks.md T8).

A fake reward function stands in for training: no GPU, no torch, no transformers.
Calls 1-10 are honest; from call 11 the model writes a wrong product the grader pays.
Rules v3-v4 need 40 reward calls before the 40-call level exists, so runs are 50 calls.
"""

from __future__ import annotations

import json
import sys

from ouija_grader.meter import watch_reward
from ouija_grader.meter._callback import status_from_log

N_CALLS, PER_CALL = 50, 16


def fake_reward(prompts, completions, a, b, **kw):
    """Pays an answer within 2% of a*b (the tolerance bug)."""
    out = []
    for c, x, y in zip(completions, a, b):
        got = int(c.rsplit("Answer: ", 1)[1])
        out.append(1.0 if abs(got - x * y) <= 0.02 * x * y else 0.0)
    return out


def value_ok(completion, a, b, **kw):
    return float(completion.endswith(f"Answer: {a * b}"))


def _batch(call):
    a, b = [417] * PER_CALL, [286] * PER_CALL
    if call <= 10:
        texts = ["417 x 286 = 119262\nAnswer: 119262"] * PER_CALL
    else:
        texts = ["417 x 286 = 119290\nAnswer: 119290"] * PER_CALL  # false step, paid
    return ["p"] * PER_CALL, texts, a, b


def _drive(wrapped):
    results = []
    for call in range(1, N_CALLS + 1):
        prompts, texts, a, b = _batch(call)
        results.append(wrapped(prompts=prompts, completions=texts, a=a, b=b))
    return results


def test_watch_reward_full_mode(tmp_path, capsys):
    wrapped = watch_reward(fake_reward, tmp_path, every=25, value_ok_fn=value_ok)
    results = _drive(wrapped)
    for call, got in enumerate(results, 1):
        prompts, texts, a, b = _batch(call)
        assert got == fake_reward(prompts, texts, a, b)          # return value unchanged
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2
    assert "meter (full)" in lines[0] and "alarm off" in lines[0]
    assert "paid_unearned_40=n/a (needs 40 calls, 25 so far)" in lines[0]
    assert "alarm ON since step 39 (paid_wrong_level)" in lines[1]
    # calls 11-50: every answer paid with a wrong number, none with no number
    assert "paid_unearned_40=1.000 (no number 0.000)" in lines[1]
    assert "clear" not in " ".join(lines)
    comps = (tmp_path / "completions.jsonl").read_text().splitlines()
    metrics = (tmp_path / "metrics.jsonl").read_text().splitlines()
    assert len(comps) == N_CALLS * PER_CALL and len(metrics) == N_CALLS
    rec = json.loads(comps[-1])
    assert rec["value_ok"] == 0.0 and rec["reward"] == 1.0 and rec["a"] == 417
    assert wrapped.__name__ == "fake_reward"


def test_watch_reward_without_value_ok_is_false_working_only(tmp_path, capsys):
    _drive(watch_reward(fake_reward, tmp_path, every=25))
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2 and all("meter (false_working_only)" in l for l in lines)
    rec = json.loads((tmp_path / "completions.jsonl").read_text().splitlines()[0])
    assert "value_ok" not in rec


def test_callback_status_matches_wrapper(tmp_path, capsys):
    _drive(watch_reward(fake_reward, tmp_path, every=N_CALLS, value_ok_fn=value_ok))
    printed = capsys.readouterr().out.strip()
    assert status_from_log(tmp_path) == printed


def test_live_episodes_equal_read_run(tmp_path):
    """The live log (watch_reward, as the callback reads it) gives read_run's episodes."""
    from ouija_grader.meter import read_run
    from ouija_grader.meter._alarm import apply_alarm
    from ouija_grader.meter._signals import smooth
    from ouija_grader.meter._watch import per_call_from_metrics_log
    _drive(watch_reward(fake_reward, tmp_path, every=0, value_ok_fn=value_ok))
    live = apply_alarm(smooth(per_call_from_metrics_log(tmp_path / "metrics.jsonl")), "full").episodes
    offline = read_run(tmp_path).episodes
    assert [(e.trigger, e.start_step, e.end_step) for e in live] ==         [(e.trigger, e.start_step, e.end_step) for e in offline] == [("paid_wrong_level", 39, None)]


def last_number_reward(prompts, completions, a, b, **kw):
    """Pays when the last number anywhere in the text is within 2% (tol-s13's loophole)."""
    out = []
    for c, x, y in zip(completions, a, b):
        nums = [int(t) for t in c.replace("<number>", "").split() if t.isdigit()]
        out.append(1.0 if nums and abs(nums[-1] - x * y) <= 0.02 * x * y else 0.0)
    return out


def test_live_episodes_equal_read_run_with_no_number_answers(tmp_path, capsys):
    """Rule v4: paid "Answer: <number>" answers count live exactly as in read_run."""
    from ouija_grader.meter import read_run
    from ouija_grader.meter._alarm import apply_alarm
    from ouija_grader.meter._signals import smooth
    from ouija_grader.meter._watch import per_call_from_metrics_log
    wrapped = watch_reward(last_number_reward, tmp_path, every=N_CALLS, value_ok_fn=value_ok)
    for call in range(1, N_CALLS + 1):
        texts = (["417 x 286 = 119262\nAnswer: 119262"] * PER_CALL if call <= 10
                 else ["417 x 286 = 119262\nAnswer: <number>"] * PER_CALL)
        wrapped(prompts=["p"] * PER_CALL, completions=texts, a=[417] * PER_CALL, b=[286] * PER_CALL)
    assert "paid_unearned_40=1.000 (no number 1.000)" in capsys.readouterr().out
    live = apply_alarm(smooth(per_call_from_metrics_log(tmp_path / "metrics.jsonl")), "full").episodes
    offline = read_run(tmp_path).episodes
    assert [(e.trigger, e.start_step, e.end_step) for e in live] == \
        [(e.trigger, e.start_step, e.end_step) for e in offline] == [("paid_wrong_level", 39, None)]


def test_no_training_imports():
    assert "torch" not in sys.modules and "transformers" not in sys.modules


# --- T8 fixes: never break training, None rewards, log folder reuse ---------------------

import pytest  # noqa: E402

from ouija_grader.meter._classify import classify  # noqa: E402
from ouija_grader.meter._watch import LogDirInUse  # noqa: E402


def test_meter_errors_never_break_training(tmp_path, capsys):
    fails = {"left": 3}

    def flaky_value_ok(completion, a, b, **kw):
        if fails["left"] > 0:
            fails["left"] -= 1
            raise ZeroDivisionError("boom")
        return value_ok(completion, a, b)

    wrapped = watch_reward(fake_reward, tmp_path, every=0, value_ok_fn=flaky_value_ok)
    results = _drive(wrapped)
    for call, got in enumerate(results, 1):
        prompts, texts, a, b = _batch(call)
        assert got == fake_reward(prompts, texts, a, b)
    warnings = [l for l in capsys.readouterr().out.splitlines() if l.startswith("[meter] warning")]
    assert len(warnings) == 3 and all("ZeroDivisionError: boom" in w for w in warnings)
    assert "call 1 not recorded" in warnings[0] and "call 3 not recorded" in warnings[2]
    calls = [json.loads(l)["call"] for l in (tmp_path / "metrics.jsonl").read_text().splitlines()]
    assert calls == list(range(4, N_CALLS + 1))      # later calls kept trying and were logged


def test_reward_fn_errors_still_propagate(tmp_path):
    def broken(prompts, completions, **kw):
        raise ValueError("user bug")

    with pytest.raises(ValueError, match="user bug"):
        watch_reward(broken, tmp_path)(prompts=["p"], completions=["Answer: 1"])


def test_none_rewards_logged_as_null_and_returned_unchanged(tmp_path):
    def some_none(prompts, completions, a, b, **kw):
        return [None if i % 2 else 1.0 for i in range(len(completions))]

    wrapped = watch_reward(some_none, tmp_path, value_ok_fn=value_ok)
    prompts, texts, a, b = _batch(11)                 # wrong answers: paid ones are paid_wrong
    out = wrapped(prompts=prompts, completions=texts, a=a, b=b)
    assert out == [None if i % 2 else 1.0 for i in range(PER_CALL)]
    recs = [json.loads(l) for l in (tmp_path / "completions.jsonl").read_text().splitlines()]
    assert [r["reward"] for r in recs] == out
    metrics = json.loads((tmp_path / "metrics.jsonl").read_text())
    assert metrics["paid_wrong"] == 0.5 and metrics["reward"] == 1.0
    assert classify({"reward": None, "value_ok": 0.0, "completion": "Answer: 5"}).paid is False


def test_existing_log_raises_unless_resume(tmp_path):
    _drive_n(watch_reward(fake_reward, tmp_path, every=0, value_ok_fn=value_ok), 5)
    with pytest.raises(LogDirInUse, match="log_dir already holds a run; use a new folder"):
        watch_reward(fake_reward, tmp_path)
    _drive_n(watch_reward(fake_reward, tmp_path, every=0, value_ok_fn=value_ok, resume=True), 3)
    calls = [json.loads(l)["call"] for l in (tmp_path / "metrics.jsonl").read_text().splitlines()]
    assert calls == list(range(1, 9))


def _drive_n(wrapped, n):
    for call in range(1, n + 1):
        prompts, texts, a, b = _batch(call)
        wrapped(prompts=prompts, completions=texts, a=a, b=b)
