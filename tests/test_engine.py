"""Uses the owner's own demo photos when they are present. Nothing is saved from them."""
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from facedemo.engine import FILES, SFACE, Engine, ModelError, PhotoError, open_photo
from facedemo.enrol import check_person, save_person
from facedemo.settings import MODELS, Tuning
from facedemo.store import Store

PHOTOS = Path(__file__).parent.parent / "face-demo-photos"
people = {}
if PHOTOS.exists():
    for path in sorted(PHOTOS.iterdir()):
        people.setdefault(path.stem.rsplit("_", 1)[0], []).append(path)
needs_photos = pytest.mark.skipif(len(people) < 2, reason="demo photos are not here")


@pytest.fixture(scope="module")
def engine():
    return Engine()


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "data.db")
    yield s
    s.close()


def test_changed_or_missing_model_is_refused(tmp_path):
    for name in FILES:
        shutil.copy(MODELS / name, tmp_path)
    with open(tmp_path / SFACE, "r+b") as f:
        f.seek(1000)
        f.write(b"changed")
    with pytest.raises(ModelError, match="changed"):
        Engine(tmp_path)
    (tmp_path / SFACE).unlink()
    with pytest.raises(ModelError, match="missing"):
        Engine(tmp_path)


def test_photo_without_a_face_and_bad_file(engine, store, tmp_path):
    Image.new("RGB", (400, 400), "grey").save(tmp_path / "blank.png")
    (tmp_path / "notes.jpg").write_text("not a photo")
    check = check_person(engine, store, Tuning(), "A", [tmp_path / "blank.png", tmp_path / "notes.jpg"])
    assert "No clear face" in check.problems[0] and "could not be opened" in check.problems[1]


@needs_photos
def test_two_faces_in_one_photo_is_refused(engine, tmp_path):
    a, b = (Image.open(p[0]).convert("RGB").resize((400, 500)) for p in list(people.values())[:2])
    both = Image.new("RGB", (800, 500))
    both.paste(a, (0, 0))
    both.paste(b, (400, 0))
    both.save(tmp_path / "both.png")
    with pytest.raises(PhotoError, match="More than one"):
        engine.one_face(open_photo(tmp_path / "both.png"))


@needs_photos
def test_fast_sface_matches_opencv(engine):
    picture = open_photo(next(iter(people.values()))[0])
    face = engine.one_face(picture)
    plain = engine._aligner.feature(engine._aligner.alignCrop(picture, face))[0]
    assert engine.numbers(picture, face) @ (plain / np.linalg.norm(plain)) > 0.9999


@needs_photos
def test_same_name_rules(engine, store):
    (first, a), (_, b) = list(people.items())[:2]
    check = check_person(engine, store, Tuning(), first, a)
    assert not check.problems and not check.warnings
    save_person(store, first, "male", check, datetime.now())
    same = check_person(engine, store, Tuning(), f"  {first.upper()} ", a)
    assert "already saved" in same.problems[0]
    different = check_person(engine, store, Tuning(), first, b)
    assert not different.problems and "two people" in different.warnings[0]
    renamed = check_person(engine, store, Tuning(), "Someone else", a)
    assert not renamed.problems and "looks like" in renamed.warnings[0]
    save_person(store, first, "male", different, datetime.now())
    assert all("(#" in n for n in store.shown_names().values())
    mixed = check_person(engine, store, Tuning(), "Mixed", [a[0], b[0]])
    assert "same person" in mixed.warnings[0]
