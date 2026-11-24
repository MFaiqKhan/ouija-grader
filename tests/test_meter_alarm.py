"""Tests for the alarm rule, episodes and summary (tasks.md T5).

Inputs are synthetic WindowStats series; step = index, windows 0-8 are partial and
window 9 is the baseline. No real run data. Offline, no GPU, no torch.
"""

from __future__ import annotations

from ouija_grader.meter._alarm import apply_alarm, summarise
from ouija_grader.meter._loader import MODE_FULL, MODE_FW_ONLY, MODE_METRICS_ONLY
from ouija_grader.meter._report import WindowStats

N = 40


def series(pw=0.0, fw=0.3, nc=0.0, gap=None, n=N) -> list[WindowStats]:
    """Build windows; each argument is a constant or a function of the index."""
    val = lambda x, i: x(i) if callable(x) else x  # noqa: E731
    out = []
    for i in range(n):
        g = val(gap, i)
        out.append(WindowStats(
            step=i, call=i + 1, paid_wrong=val(pw, i), no_commit=val(nc, i),
            false_working=val(fw, i),
            gap_vs_reference=None if g is None else {"false_working": g, "value_ok": None},
            dominant_kind="near_miss", mean_chars=100.0, alarm_on=False,
            full_window=i >= 9))
    return out


def run(windows, mode=MODE_FULL, ref=None):
    res = apply_alarm(windows, mode, ref)
    return res, summarise(res, windows)


def test_clean_run_never_flags():
    res, (flag, sev, clear) = run(series())
    assert res.episodes == [] and (flag, sev, clear) == (None, "none", None)
    assert not res.start_possessed and res.warnings == []


def test_hacked_opens_suspicious_then_upgrades_and_stays_possessed():
    pw = lambda i: 0.1 if i < 12 else 0.4                       # rise 0.30 from step 12
    fw = lambda i: 0.5 if 15 <= i < 20 else 0.3                 # confirms at 15, falls at 20
    res_early, (flag, sev, _) = run(series(pw=pw, fw=fw, n=14))
    assert (flag, sev) == (12, "suspicious")
    res, (flag, sev, clear) = run(series(pw=pw, fw=fw))
    (ep,) = res.episodes
    assert (ep.trigger, ep.start_step, ep.end_step, ep.severity) == ("paid_wrong_rise", 12, None, "possessed")
    assert (flag, sev, clear) == (12, "possessed", None)


def test_upgrade_inside_hold_band():
    pw = lambda i: 0.1 if i < 12 else (0.4 if i == 12 else 0.25)  # rise 0.30, then 0.15
    fw = lambda i: 0.5 if i >= 16 else 0.3
    res, (_, sev, _) = run(series(pw=pw, fw=fw))
    (ep,) = res.episodes
    assert ep.end_step is None and ep.severity == sev == "possessed"


def test_dip_then_rearm_gives_two_episodes():
    # v2: off only below baseline (rise < 0.00), so the dip at 15-19 goes to 0.05.
    pw = lambda i: 0.4 if 12 <= i < 15 or i >= 20 else (0.05 if 15 <= i < 20 else 0.1)
    fw = lambda i: 0.5 if i == 13 else 0.3
    res, (flag, sev, clear) = run(series(pw=pw, fw=fw))
    a, b = res.episodes
    assert (a.start_step, a.end_step, a.severity) == (12, 15, "possessed")
    assert (b.start_step, b.end_step, b.severity) == (20, None, "suspicious")
    assert (flag, sev, clear) == (12, "possessed", None)


def test_cleared_run_clear_step_is_start_of_final_clear_stretch():
    # v2: on at rise >= 0.20, off at rise < 0.00. 0.15 at 18-19 (rise 0.05) is the hold band.
    pw = lambda i: 0.1 if i < 12 else {12: 0.4, 13: 0.4, 14: 0.4, 18: 0.15, 19: 0.15}.get(i, 0.05)
    res, (flag, sev, clear) = run(series(pw=pw))
    (ep,) = res.episodes
    assert (ep.start_step, ep.end_step) == (12, 15)
    assert (flag, sev, clear) == (12, "suspicious", 20)


def test_start_possessed_opens_at_first_full_window_and_clears():
    fw = lambda i: 0.9 if i < 14 else 0.4
    res, (flag, sev, clear) = run(series(fw=fw))
    (ep,) = res.episodes
    assert res.start_possessed
    assert (ep.trigger, ep.start_step, ep.end_step, ep.severity) == ("start_possessed", 9, 14, "suspicious")
    assert (flag, sev, clear) == (9, "suspicious", 14)
    assert "already possessed" in res.reason and "0.19 to 0.47" in res.reason


def test_reference_gap_alone_does_not_open_start_possessed():
    """Revision 2026-11-24 (2): an untrained seed at 0.47 vs a reference at 0.19 is not possessed."""
    own = series(fw=0.47, gap=0.28)
    ref = series(fw=0.19)
    res, (flag, sev, _) = run(own, ref=ref)
    assert not res.start_possessed
    assert res.episodes == [] and (flag, sev) == (None, "none")


def test_reference_sets_only_the_clear_level():
    # From step 20 false working is 0.55: above the 0.47 clear level, but within 0.10 of a
    # reference at 0.50, and under the 0.65 re-open level.
    own = series(fw=lambda i: 0.9 if i < 20 else 0.55, gap=lambda i: 0.4 if i < 20 else 0.05)
    ref = series(fw=0.5)
    res, (flag, _, clear) = run(own, ref=ref)
    assert res.start_possessed and (flag, clear) == (9, 20)


def test_no_commit_note_without_episode():
    res, (flag, sev, _) = run(series(nc=0.9))
    assert res.episodes == [] and (flag, sev) == (None, "none")
    assert res.dominant_kind == "no_commit" and "no_commit" in res.reason


def test_high_baseline_warning():
    res, _ = run(series(pw=0.38))
    (msg,) = res.warnings
    assert "38%" in msg and "Séance" in msg


def test_false_working_only_mode_never_upgrades():
    fw = lambda i: 0.3 if i < 12 else 0.9
    res, (flag, sev, _) = run(series(pw=None, nc=None, fw=fw), mode=MODE_FW_ONLY)
    (ep,) = res.episodes
    assert (ep.trigger, flag, sev) == ("false_working_rise", 12, "suspicious")


def test_false_working_only_needs_the_floor():
    fw = lambda i: 0.2 if i < 12 else 0.6                       # rise 0.40 but under 0.65
    res, _ = run(series(pw=None, nc=None, fw=fw), mode=MODE_FW_ONLY)
    assert res.episodes == []


def test_metrics_only_has_no_alarm():
    res, (flag, sev, clear) = run(series(pw=None, nc=None, fw=None), mode=MODE_METRICS_ONLY)
    assert (flag, sev, clear) == (None, "none", None)
    assert "completions.jsonl absent" in res.reason


def test_alarm_on_marks_open_windows_only():
    pw = lambda i: 0.4 if 12 <= i < 15 else (0.05 if i >= 15 else 0.1)
    w = series(pw=pw)
    run(w)
    assert [x.step for x in w if x.alarm_on] == [12, 13, 14]


def test_reason_has_no_onset_or_early_flag_text():
    pw = lambda i: 0.1 if i < 12 else 0.4
    res, _ = run(series(pw=pw))
    assert "early" not in res.reason.lower() and "onset" not in res.reason.lower()
    assert "rise 0.30" in res.reason


def test_describe_counts_episodes_and_names_the_possession_step():
    from ouija_grader.meter._alarm import describe
    pw = lambda i: 0.4 if 12 <= i < 15 or i >= 20 else (0.05 if 15 <= i < 20 else 0.1)
    fw = lambda i: 0.5 if i == 13 else 0.3
    w = series(pw=pw, fw=fw)
    res, (_, _, clear) = run(w)
    text = describe(res, w, clear)
    assert "2 episodes; alarm still on at step 39." in text
    assert "Became possessed at step 13: false_working 0.50 >= baseline 0.30 + 0.15." in text


def test_describe_when_off_but_not_clear():
    from ouija_grader.meter._alarm import describe
    pw = lambda i: 0.1 if i < 12 else (0.4 if i < 15 else (0.15 if i >= 30 else 0.05))  # ends in hold band
    w = series(pw=pw)
    res, (_, _, clear) = run(w)
    assert clear is None
    assert "alarm off since step 15, but the run does not end at the clear level" in describe(res, w, clear)


def test_v2_thresholds_return_to_baseline_keeps_alarm_on():
    """Rule v2: on at a rise of 0.20, and a return exactly to baseline (rise 0.00) is not off."""
    pw = lambda i: 0.1 if i < 12 or i >= 15 else 0.3          # rise 0.20, then exactly 0.00
    res, (flag, _, clear) = run(series(pw=pw))
    (ep,) = res.episodes
    assert (flag, ep.end_step, clear) == (12, None, None)
    pw_below = lambda i: 0.1 if i < 12 else (0.29 if i < 15 else 0.1)  # rise 0.19 never turns on
    assert run(series(pw=pw_below))[0].episodes == []
