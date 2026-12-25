import time

import pytest

from facedemo.check import best_settings, judge, read_codes, report, run_trial
from facedemo.settings import Tuning
from tests.test_session import FakeCamera
from tests.test_watch import ASHA, STRANGER, World

GROUPS = {4: "male", 5: "girl"}


def test_codes():
    assert read_codes("p4, U1-Girl", GROUPS) == [("P4", "known", 4, "male"), ("U1", "unknown", None, "girl")]
    for bad in ("P9", "U1", "Asha", "", "P4 P4"):
        with pytest.raises(ValueError):
            read_codes(bad, GROUPS)


def test_judging():
    people = read_codes("P4 U1-male", GROUPS)
    good = judge(people, [(4, 0.4)], [4], {"male": 2})
    assert good["wrong_names"] == 0 and good["people"][0]["on_time"] and good["people"][1]["counted"]
    assert not judge(people, [(4, 1.4)], [4], {"male": 2})["people"][0]["on_time"]
    assert not judge(people, [(4, 0.4), (4, 0.4)], [4], {"male": 2})["people"][0]["on_time"]
    bad = judge(people, [(5, 0.4)], [5], {"girl": 1, "male": 1})
    assert bad["wrong_names"] == 1 and not bad["people"][0]["named"]


def test_report_uses_codes_and_shows_kids():
    trial = judge(read_codes("P4 U1-girl", GROUPS), [(4, 0.4)], [4], {"male": 1, "girl": 1})
    text = report([trial])
    assert "boys and girls" in text and "P4    1 of 1 right" in text and "too few tests" in text


def test_calibration_avoids_wrong_names_first():
    found = best_settings([(1, 0.7, 0.1)] * 50 + [(1, 0.42, 0.1)] * 5 + [(0, 0.45, 0.1)] * 3)
    assert found["wrong"] == 0 and found["right"] == 50 and found["threshold"] > 0.45


def test_trial_leaves_normal_data_alone(tmp_path):
    world = World(tmp_path)
    world.store.close()
    (tmp_path / "w.db").rename(tmp_path / "face-demo.db")
    before = (tmp_path / "face-demo.db").read_bytes()
    world.engine.people = [ASHA, STRANGER]
    asha = world.ids["Asha"]
    people = read_codes(f"P{asha} U1-male", {asha: "girl"})
    trial = run_trial(world.engine, tmp_path, Tuning(), people, lambda s: time.sleep(1.5), FakeCamera)
    assert trial["wrong_names"] == 0 and trial["people"][0]["named"] and trial["people"][1]["counted"]
    assert (tmp_path / "face-demo.db").read_bytes() == before
