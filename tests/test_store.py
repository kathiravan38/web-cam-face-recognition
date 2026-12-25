import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from facedemo.store import SCHEMA, Store, StoreError

NOW = datetime(2026, 12, 25, 14, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))


def photos(n=2, image=b"jpg"):
    return [(image, np.ones(128, np.float32))] * n


def add(store, name="Ravi", n=2, image=b"jpg", group="male"):
    return store.add_person(name, group, NOW.date(), NOW, photos(n, image), "test")


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "data.db")
    yield s
    s.close()


def test_schema_is_the_approved_one():
    text = (Path(__file__).parent.parent / "docs/architecture/face-recognition-demo/database-design.md").read_text("utf-8")
    approved = text.split("```sql\n")[1].split("```")[0]
    assert SCHEMA.strip() == approved[approved.index("CREATE TABLE person"):].strip()


@pytest.mark.parametrize("n", [0, 1, 6])
def test_wrong_number_of_photos_saves_nothing(store, n):
    with pytest.raises(ValueError):
        add(store, n=n)
    assert store.people() == []


def test_a_failed_photo_saves_nothing(store):
    with pytest.raises(sqlite3.IntegrityError):
        store.add_person("Ravi", "male", NOW.date(), NOW, [(b"x", np.ones(128)), (b"x", np.ones(5))], "test")
    assert store.people() == []


def test_list_stops_at_fifty(store):
    for i in range(50):
        add(store, f"P{i}")
    with pytest.raises(ValueError, match="full"):
        add(store, "One more")


def test_shared_names_get_a_number(store):
    a, b, c = add(store, "Ravi"), add(store, "ravi"), add(store, "Asha")
    assert store.shown_names() == {a: f"Ravi (#{a})", b: f"ravi (#{b})", c: "Asha"}


def test_repeating_a_visit_does_not_store_it_twice(store):
    p = add(store)
    assert store.arrive(p, NOW, b"pic") == store.arrive(p, NOW, b"pic")
    assert len(store.visits()) == 1


def test_leaving_time_never_before_arrival(store):
    v = store.arrive(add(store), NOW, b"pic")
    store.leave(v, NOW - timedelta(hours=1))
    assert store.visits()[0][3] == store.visits()[0][2]


def test_removing_a_person_removes_everything_but_totals(store):
    p, other = add(store, image=b"SECRETPHOTO" * 900), add(store, "Asha")
    store.arrive(p, NOW, b"SECRETVISIT" * 900)
    store.count(NOW.date(), "male")
    assert b"SECRETPHOTO" in store.path.read_bytes()
    store.remove_person(p)
    assert [row[0] for row in store.people()] == [other] and store.visits() == [] and list(store.faces()) == [other]
    assert store.totals(NOW.date()) == {"male": 1}
    data = store.path.read_bytes()
    assert b"SECRETPHOTO" not in data and b"SECRETVISIT" not in data


def test_data_survives_a_restart(tmp_path):
    s = Store(tmp_path / "d.db")
    p = add(s, "ஆஷா")
    s.count(date(2026, 12, 24), "girl")
    s.close()
    s = Store(tmp_path / "d.db")
    assert s.people()[0][:2] == (p, "ஆஷா") and s.all_totals() == [("2026-12-24", {"girl": 1})]
    s.close()


def test_damaged_file_gives_a_clear_message(tmp_path):
    (tmp_path / "d.db").write_bytes(b"this is not a database" * 100)
    with pytest.raises(StoreError, match="damaged"):
        Store(tmp_path / "d.db")
