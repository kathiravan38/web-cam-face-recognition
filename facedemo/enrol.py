"""Checks before a person is added."""
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .engine import MODEL_NAME, PhotoError, open_photo, to_jpeg
from .settings import MAX_PHOTOS, MIN_PHOTOS


@dataclass
class Check:
    photos: list = field(default_factory=list)    # (picture bytes, face numbers)
    problems: list = field(default_factory=list)  # the person cannot be saved
    warnings: list = field(default_factory=list)  # the operator decides


def same_name(a, b):
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def check_person(engine, store, tuning, name, paths):
    result = Check()
    if not name.strip():
        result.problems.append("Enter a name.")
    if not MIN_PHOTOS <= len(paths) <= MAX_PHOTOS:
        result.problems.append(f"Choose {MIN_PHOTOS} to {MAX_PHOTOS} photos.")
    if result.problems:
        return result
    for path in paths:
        try:
            picture = open_photo(path)
            result.photos.append((to_jpeg(picture), engine.numbers(picture, engine.one_face(picture))))
        except PhotoError as error:
            result.problems.append(f"{Path(path).name}: {error}")
    if result.problems:
        return result

    new = np.array([numbers for _, numbers in result.photos])
    if (new @ new.T).min() < tuning.threshold:
        result.warnings.append("These photos may not all show the same person.")

    # Each new photo's best match with a saved person, averaged over the new photos.
    alike = {i: float((new @ saved.T).max(axis=1).mean()) for i, saved in store.faces().items()}
    shown = store.shown_names()
    names = {i: n for i, n, *_ in store.people()}
    matches = [i for i, score in alike.items() if score >= tuning.threshold]
    shared = [i for i, other in names.items() if same_name(other, name)]
    if set(matches) & set(shared):
        result.problems.append(f"{names[(set(matches) & set(shared)).pop()]} is already saved, and the face is the same.")
        return result
    if shared:
        result.warnings.append(f"The name {names[shared[0]]} is already used by someone with a different face. "
                               "They will be saved as two people, with a number after each name.")
    if matches:
        best = max(matches, key=alike.get)
        result.warnings.append(f"This face looks like {shown[best]}, who is already saved.")
    return result


def save_person(store, name, group, check, now):
    if check.problems:
        raise ValueError("This person cannot be saved.")
    return store.add_person(name, group, now.date(), now, check.photos, MODEL_NAME)
