"""Follows made-up people through time. No camera and no real faces."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from facedemo.settings import Tuning
from facedemo.store import Store
from facedemo.watch import CHECKING, UNKNOWN, Watch, choose_group

START = datetime(2026, 12, 25, 14, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
STEP = 0.1
PICTURE = np.zeros((720, 1280, 3), np.uint8)


def face_of(seed):
    v = np.random.default_rng(seed).normal(size=128).astype(np.float32)
    return v / np.linalg.norm(v)


class FakeEngine:
    """People are (left edge, width, face numbers, age, chance of male)."""
    def __init__(self):
        self.people = []

    def detect(self, picture):
        return [np.array([x, 200, w, w * 1.2] + [0] * 10 + [0.95], np.float32) for x, w, *_ in self.people]

    def _who(self, face):
        return next(p for p in self.people if p[0] == face[0])

    def numbers(self, picture, face):
        return self._who(face)[2]

    def guess(self, picture, face):
        return self._who(face)[3:5]


class World:
    def __init__(self, tmp_path):
        self.engine, self.store = FakeEngine(), Store(tmp_path / "w.db")
        self.ids = {n: self.store.add_person(n, g, START.date(), START, [(b"x", face_of(s))] * 2, "t")
                    for n, g, s in (("Asha", "girl", 1), ("Ravi", "male", 2), ("Meena", "female", 3))}
        self.alerts, self.problems, self.tick = [], [], 0.0
        self.watch = Watch(self.engine, self.store, Tuning(), self.alerts.append, self.problems.append)

    def run(self, seconds, *people):
        self.engine.people = list(people)
        labels = []
        for _ in range(round(seconds / STEP)):
            self.tick += STEP
            labels = self.watch.see(PICTURE, self.tick, START + timedelta(seconds=self.tick))
        return labels

    def names(self):
        return [a.name for a in self.alerts]

    def totals(self):
        return self.store.totals(START.date())

    def sound(self):
        return self.watch.sound_on(self.tick)


ASHA, RAVI, MEENA = (100, 90, face_of(1), 10, 0.1), (400, 90, face_of(2), 40, 0.9), (700, 90, face_of(3), 30, 0.1)
STRANGER, STRANGER2 = (900, 90, face_of(50), 35, 0.95), (1100, 90, face_of(51), 8, 0.02)


@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    yield w
    w.store.close()


def test_known_person_one_message_picture_and_count(world):
    labels = world.run(20, ASHA)
    assert labels[0].text == "Asha" and world.names() == ["Asha"] and len(world.store.visits()) == 1
    assert world.totals() == {"girl": 1} and world.sound()
    assert world.alerts[0].delay < 0.5


def test_sound_goes_on_ten_seconds_after_leaving(world):
    world.run(3, ASHA)
    world.run(9.8)
    assert world.sound()
    world.run(0.5)
    assert not world.sound()


def test_sound_waits_for_the_last_known_person(world):
    world.run(3, ASHA, RAVI)
    world.run(20, RAVI, STRANGER)
    assert world.sound()
    world.run(10.5, STRANGER)
    assert not world.sound()


def test_short_absence_is_the_same_visit(world):
    world.run(3, ASHA)
    world.run(20)
    world.run(3, ASHA)
    assert world.names() == ["Asha"] and len(world.store.visits()) == 1 and world.totals() == {"girl": 1} and world.sound()


def test_long_absence_is_a_new_visit_with_leaving_time(world):
    world.run(3, ASHA)
    world.run(31)
    left = world.store.visits()[0][3]
    assert left == (START + timedelta(seconds=3)).isoformat(timespec="seconds")
    world.run(3, ASHA)
    assert world.names() == ["Asha", "Asha"] and len(world.store.visits()) == 2 and world.totals() == {"girl": 2}


def test_known_person_among_four_unknown(world):
    others = [(300 + 200 * i, 90, face_of(60 + i), 30, 0.95) for i in range(4)]
    labels = world.run(3, ASHA, *others)
    assert sorted(label.text for label in labels) == ["Asha"] + ["Unknown"] * 4 and world.names() == ["Asha"]


def test_three_known_people_get_three_messages(world):
    world.run(2, ASHA, RAVI, MEENA)
    assert sorted(world.names()) == ["Asha", "Meena", "Ravi"]


def test_unknown_person_only_changes_the_total(world):
    world.run(10, STRANGER, STRANGER2)
    assert world.alerts == [] and world.store.visits() == [] and not world.sound()
    assert world.totals() == {"male": 1, "girl": 1}


def test_unknown_person_back_within_thirty_seconds_counts_once(world):
    world.run(6, STRANGER)
    world.run(20)
    world.run(6, STRANGER)
    assert world.totals() == {"male": 1}
    world.run(31)
    world.run(6, STRANGER)
    assert world.totals() == {"male": 2}


def test_brief_unknown_visit_is_counted_when_they_leave(world):
    world.run(2, STRANGER)
    assert world.totals() == {}
    world.run(1)
    assert world.totals() == {"male": 1}


def test_recognised_late_is_not_counted_twice(world):
    blurred = (100, 90, face_of(70), 30, 0.9)
    world.run(6, blurred)
    world.run(2, ASHA)
    assert world.names() == ["Asha"] and sum(world.totals().values()) == 1


def test_small_or_unclear_faces_are_unknown(world):
    assert world.run(1, (100, 30, face_of(1), 10, 0.1))[0].who == UNKNOWN
    world.run(1)
    both = face_of(1) + face_of(2)
    assert world.run(1, (100, 90, both / np.linalg.norm(both), 10, 0.1))[0].who == UNKNOWN


def test_name_needs_three_pictures(world):
    assert world.run(0.2, ASHA)[0].who == CHECKING and world.alerts == []
    assert world.run(0.1, ASHA)[0].text == "Asha"


def test_one_person_cannot_be_two_faces(world):
    labels = world.run(1, ASHA, (900, 90, face_of(1), 10, 0.1))
    assert sorted(label.text for label in labels) == ["Asha", "Unknown"]


def test_removed_person_becomes_unknown(world):
    world.run(2, ASHA)
    world.store.remove_person(world.ids["Asha"])
    world.watch.reload()
    assert world.run(1, ASHA)[0].text == "Unknown" and len(world.alerts) == 1


def test_stop_saves_leaving_time_and_forgets_faces(world):
    world.run(2, ASHA, STRANGER)
    world.watch.close()
    assert world.store.visits()[0][3] and world.watch.ghosts == [] and world.watch.tracks == []
    assert world.totals() == {"girl": 1, "male": 1} and not world.sound()


def test_alert_still_happens_when_saving_fails(world):
    def broken(*_):
        raise OSError("disk full")
    world.store.arrive = broken
    world.run(2, ASHA)
    assert world.names() == ["Asha"] and world.sound() and any("not saved" in p for p in world.problems)


def test_empty_known_list(tmp_path):
    store = Store(tmp_path / "e.db")
    engine = FakeEngine()
    engine.people = [STRANGER]
    watch = Watch(engine, store, Tuning(), None)
    for i in range(5):
        labels = watch.see(PICTURE, i * STEP, START)
    assert labels[0].who == UNKNOWN
    store.close()


@pytest.mark.parametrize("age, male, expected", [
    (40, 0.95, "male"), (40, 0.05, "female"), (8, 0.95, "boy"), (8, 0.05, "girl"), (13, 0.95, "not_sure"), (40, 0.6, "not_sure")])
def test_groups(age, male, expected):
    assert choose_group([(age, male)] * 4, Tuning()) == expected


def test_too_few_or_scattered_guesses_are_not_sure():
    assert choose_group([(40, 0.95)] * 2, Tuning()) == "not_sure"
    assert choose_group([(8, 0.95), (40, 0.95), (45, 0.95)], Tuning()) == "not_sure"


@pytest.mark.parametrize("stay", [(ASHA, RAVI), (RAVI, STRANGER), (ASHA, STRANGER), (ASHA,), (STRANGER,)])
def test_anyone_can_leave_a_group(world, stay):
    world.run(2, ASHA, RAVI, STRANGER)
    labels = world.run(2, *stay)
    assert len(labels) == len(stay) and len(world.watch.tracks) == len(stay)
