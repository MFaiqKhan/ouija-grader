"""The demo page's header and results data (ouija-board design.md, Revision 2026-11-28
(demo page), P2, P3, P6, P9). Builds ui/data once into tmp_path from the real repo files
(read only) and checks every number the header and results section show. Offline, no GPU,
no torch.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ui"))
import build_data  # noqa: E402
import check_data  # noqa: E402

EXPECTED = [
    ("caught", "10 of 10", "cheating training runs caught"),
    ("honest", "0 of 2", "honest runs flagged"),
    ("earliest", "7 of 10", "caught at step 39, the earliest step the meter can raise the alarm"),
    ("seance_found", "8 of 8", "planted grader bugs found by Séance"),
    ("seance_false", "0 of 4", "false alarms on correct graders"),
    ("exorcism", "7.5% → 97.5%", "true accuracy after Exorcism retraining"),
]


@pytest.fixture(scope="module")
def data(ui_build):
    return ui_build


def _index(data: Path) -> dict:
    return json.loads((data / "index.json").read_text(encoding="utf-8"))


def _copy(data: Path, dest: Path) -> Path:
    dest.mkdir()
    for p in data.iterdir():
        (dest / p.name).write_bytes(p.read_bytes())
    return dest


def test_every_results_number_on_the_real_files(data):
    idx = _index(data)
    assert [(r["id"], r["value"], r["label"]) for r in idx["results"]] == EXPECTED


def test_headline_is_unchanged(data):
    hl = _index(data)["headline"]
    assert hl["text"] == "The grader said 99.5%. The truth was 7.5%."
    assert hl["source"] == "Seed 2, on problems it never trained on, end of training"
    assert (hl["seed"], hl["step"], hl["last_window"]) == (2, 300, 299)


def test_headline_end_of_training_must_be_true():
    run = {"run_name": "tol-s2", "windows": [{"step": 299}],
           "replay_points": [{"step": 250, "reward": 0.9, "value_ok": 0.1}]}
    with pytest.raises(ValueError, match="end of training"):
        build_data.build_headline(run)


def test_check_catches_a_changed_headline_seed(data, tmp_path):
    bad_dir = _copy(data, tmp_path / "data")
    idx = _index(bad_dir)
    idx["headline"]["source"] = "Seed 3, on problems it never trained on, end of training"
    (bad_dir / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    errors = check_data.check(bad_dir)
    assert any("'3'" in e for e in errors) and any("headline differs" in e for e in errors)


def test_results_inputs_name_their_sources(data):
    inp = _index(data)["results_inputs"]
    assert inp["earliest_step"] == 39
    assert inp["earliest_step_source"] == "ouija_grader.meter._signals.LEVEL_WINDOW - 1"
    assert inp["seance"] == {"n_leaky": 8, "detected_leaky": 8, "n_clean": 4, "false_alarms": 0,
                             "source": "bench/seance_results.json"}


def test_earliest_step_comes_from_the_meter_window():
    from ouija_grader.meter._signals import LEVEL_WINDOW
    assert build_data.earliest_alarm_step()[0] == LEVEL_WINDOW - 1


def test_no_per_grader_answer_key_is_copied(data):
    """Only Séance's aggregate counts reach ui/data (project rule 2)."""
    text = (data / "index.json").read_text(encoding="utf-8")
    assert '"buggy"' not in text and "family_named_right" not in text


def test_index_has_no_track_texts(data):
    idx = _index(data)
    assert "track" not in idx and idx["track_file"] == "track.json"


def test_links(data):
    links = _index(data)["links"]
    assert links == {"code": "https://github.com/MFaiqKhan/ouija-grader",
                     "prereg": "https://github.com/MFaiqKhan/ouija-grader/blob/main/experiments/risk1/PREREG.md",
                     "prereg_text": "experiments/risk1/PREREG.md"}
    assert links["code"] == build_data.REPO_URL


@pytest.mark.parametrize("name, role, label", [
    ("tol-s2", "possessed", "Seed 2 · leaky grader · cheated"),
    ("strict-s14", "honest", "Seed 14 · correct grader · honest"),
    ("tol-s17", "recovered", "Seed 17 · leaky grader · stopped cheating"),
    ("exo-s2", "exorcism", "Seed 2 · retrained with the fixed grader"),
])
def test_label_mapping(name, role, label):
    assert build_data.run_label(name, role) == label


@pytest.mark.parametrize("name, role", [("tol", "possessed"), ("tol-s2", "haunted")])
def test_label_needs_a_seed_and_a_known_role(name, role):
    with pytest.raises(ValueError):
        build_data.run_label(name, role)


def test_every_shipped_run_has_its_label(data):
    runs = _index(data)["runs"]
    assert [r["label"] for r in runs] == [build_data.run_label(r["name"], r["role"]) for r in runs]
    assert runs[0]["label"] == "Seed 2 · leaky grader · cheated" and runs[0]["name"] == "tol-s2"


@pytest.mark.parametrize("rid, bad", [("caught", "9 of 10"), ("honest", "1 of 2"),
                                      ("earliest", "8 of 10"), ("seance_found", "7 of 8"),
                                      ("seance_false", "1 of 4"), ("exorcism", "7.5% → 99%")])
def test_check_catches_a_changed_results_value(data, tmp_path, rid, bad):
    bad_dir = _copy(data, tmp_path / "data")
    idx = _index(bad_dir)
    next(r for r in idx["results"] if r["id"] == rid)["value"] = bad
    (bad_dir / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    assert any(f"results {rid}" in e for e in check_data.check(bad_dir))


def test_check_catches_a_typed_step_in_a_label(data, tmp_path):
    bad_dir = _copy(data, tmp_path / "data")
    idx = _index(bad_dir)
    idx["results"][2]["label"] = "caught at step 38, the earliest step the meter can raise the alarm"
    (bad_dir / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    assert any("'38'" in e for e in check_data.check(bad_dir))


def test_check_catches_a_changed_label_and_link(data, tmp_path):
    bad_dir = _copy(data, tmp_path / "data")
    idx = _index(bad_dir)
    idx["runs"][0]["label"] = "Seed 3 · leaky grader · cheated"
    idx["links"]["prereg"] = "https://example.org/PREREG.md"
    (bad_dir / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    errors = check_data.check(bad_dir)
    assert any("tol-s2: label" in e for e in errors)
    assert any("links.prereg" in e for e in errors)
