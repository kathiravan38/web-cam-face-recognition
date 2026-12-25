"""The database: people, photos, visits and daily totals. See docs database-design.md."""
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from .settings import MAX_PEOPLE, MAX_PHOTOS, MIN_PHOTOS

VERSION = 1
SCHEMA = """
CREATE TABLE person (
  person_id  INTEGER PRIMARY KEY AUTOINCREMENT,
  name       TEXT NOT NULL CHECK (trim(name) <> ''),
  group_name TEXT NOT NULL
             CHECK (group_name IN ('male','female','boy','girl')),
  agreed_on  TEXT NOT NULL,
  added_at   TEXT NOT NULL
) STRICT;

CREATE TABLE photo (
  photo_id   INTEGER PRIMARY KEY,
  person_id  INTEGER NOT NULL
             REFERENCES person(person_id) ON DELETE CASCADE,
  image      BLOB NOT NULL,
  face_data  BLOB NOT NULL CHECK (length(face_data) = 512),
  model_name TEXT NOT NULL
) STRICT;

CREATE TABLE visit (
  visit_id   INTEGER PRIMARY KEY,
  person_id  INTEGER NOT NULL
             REFERENCES person(person_id) ON DELETE CASCADE,
  arrived_at TEXT NOT NULL,
  left_at    TEXT,
  picture    BLOB NOT NULL,
  UNIQUE (person_id, arrived_at),
  CHECK (left_at IS NULL
         OR julianday(left_at) >= julianday(arrived_at))
) STRICT;

CREATE TABLE daily_count (
  day        TEXT NOT NULL,
  group_name TEXT NOT NULL
             CHECK (group_name IN
                    ('male','female','boy','girl','not_sure')),
  total      INTEGER NOT NULL CHECK (total > 0),
  PRIMARY KEY (day, group_name)
) STRICT;

CREATE INDEX photo_by_person ON photo(person_id);
CREATE INDEX visit_by_time   ON visit(arrived_at);
"""


class StoreError(Exception):
    """The saved data cannot be used. The message is safe to show."""


def stamp(moment):
    """A time with its time zone, such as 2026-12-25T14:32:08+05:30."""
    return moment.astimezone().isoformat(timespec="seconds")


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None, timeout=5)
        try:
            self._db.execute("PRAGMA foreign_keys = ON")
            self._db.execute("PRAGMA secure_delete = ON")
            if self._db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise StoreError("The saved data file is damaged.")
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0 and not self._db.execute("SELECT 1 FROM sqlite_master").fetchone():
                self._db.executescript(f"BEGIN; {SCHEMA} PRAGMA user_version = {VERSION}; COMMIT;")
            elif version != VERSION:
                raise StoreError("The saved data file belongs to a different version of this app.")
        except sqlite3.DatabaseError as error:
            self._db.close()
            raise StoreError("The saved data file is damaged or in use by another program.") from error
        except StoreError:
            self._db.close()
            raise

    def close(self):
        with self._lock:
            self._db.close()

    @contextmanager
    def _change(self):
        """All of the changes inside are saved, or none of them."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def _read(self, query, values=()):
        with self._lock:
            return self._db.execute(query, values).fetchall()

    # People

    def add_person(self, name, group, agreed_on, added_at, photos, model_name):
        """photos is a list of (picture bytes, 128 face numbers)."""
        name = " ".join(name.split())
        if not MIN_PHOTOS <= len(photos) <= MAX_PHOTOS:
            raise ValueError(f"Choose {MIN_PHOTOS} to {MAX_PHOTOS} photos.")
        with self._change() as db:
            if db.execute("SELECT count(*) FROM person").fetchone()[0] >= MAX_PEOPLE:
                raise ValueError(f"The list is full. It can hold {MAX_PEOPLE} people.")
            person_id = db.execute(
                "INSERT INTO person(name, group_name, agreed_on, added_at) VALUES (?,?,?,?)",
                (name, group, agreed_on.isoformat(), stamp(added_at))).lastrowid
            for image, numbers in photos:
                db.execute("INSERT INTO photo(person_id, image, face_data, model_name) VALUES (?,?,?,?)",
                           (person_id, image, np.asarray(numbers, "<f4").tobytes(), model_name))
        return person_id

    def people(self):
        """(person_id, name, group, agreed_on, number of photos), by name."""
        return self._read("""SELECT person_id, name, group_name, agreed_on,
            (SELECT count(*) FROM photo WHERE photo.person_id = person.person_id)
            FROM person ORDER BY name COLLATE NOCASE, person_id""")

    def shown_names(self):
        """Names for the screen. People who share a name also get their number."""
        rows = self._read("SELECT person_id, name FROM person")
        used = {}
        for _, name in rows:
            used[name.casefold()] = used.get(name.casefold(), 0) + 1
        return {i: f"{name} (#{i})" if used[name.casefold()] > 1 else name for i, name in rows}

    def groups(self):
        return dict(self._read("SELECT person_id, group_name FROM person"))

    def faces(self):
        """{person_id: array of face numbers, one row per photo}"""
        found = {}
        for person_id, data in self._read("SELECT person_id, face_data FROM photo ORDER BY photo_id"):
            found.setdefault(person_id, []).append(np.frombuffer(data, "<f4"))
        return {i: np.array(rows) for i, rows in found.items()}

    def first_photo(self, person_id):
        rows = self._read("SELECT image FROM photo WHERE person_id = ? ORDER BY photo_id LIMIT 1", (person_id,))
        return rows[0][0] if rows else None

    def change_group(self, person_id, group):
        with self._change() as db:
            db.execute("UPDATE person SET group_name = ? WHERE person_id = ?", (group, person_id))

    def remove_person(self, person_id):
        with self._change() as db:
            db.execute("DELETE FROM person WHERE person_id = ?", (person_id,))

    # Visits

    def arrive(self, person_id, at, picture):
        """Save a visit. Safe to repeat: the same visit is never stored twice."""
        with self._change() as db:
            db.execute("""INSERT INTO visit(person_id, arrived_at, picture) VALUES (?,?,?)
                ON CONFLICT(person_id, arrived_at) DO NOTHING""", (person_id, stamp(at), picture))
            return db.execute("SELECT visit_id FROM visit WHERE person_id = ? AND arrived_at = ?",
                              (person_id, stamp(at))).fetchone()[0]

    def leave(self, visit_id, at):
        """The time never goes before arrival, even if the computer's clock was changed."""
        with self._change() as db:
            db.execute("""UPDATE visit SET left_at =
                CASE WHEN julianday(?1) < julianday(arrived_at) THEN arrived_at ELSE ?1 END
                WHERE visit_id = ?2""", (stamp(at), visit_id))

    def visits(self, limit=200, before=None):
        """(visit_id, person_id, arrived_at, left_at), newest first."""
        return self._read("""SELECT visit_id, person_id, arrived_at, left_at FROM visit
            WHERE ?1 IS NULL OR visit_id < ?1 ORDER BY visit_id DESC LIMIT ?2""", (before, limit))

    def visit_picture(self, visit_id):
        rows = self._read("SELECT picture FROM visit WHERE visit_id = ?", (visit_id,))
        return rows[0][0] if rows else None

    def visit_count(self, person_id):
        return self._read("SELECT count(*) FROM visit WHERE person_id = ?", (person_id,))[0][0]

    def delete_visit(self, visit_id):
        with self._change() as db:
            db.execute("DELETE FROM visit WHERE visit_id = ?", (visit_id,))

    # Daily totals

    def count(self, day, group):
        with self._change() as db:
            db.execute("""INSERT INTO daily_count VALUES (?,?,1)
                ON CONFLICT(day, group_name) DO UPDATE SET total = total + 1""", (day.isoformat(), group))

    def totals(self, day):
        return dict(self._read("SELECT group_name, total FROM daily_count WHERE day = ?", (day.isoformat(),)))

    def all_totals(self):
        """[(day, {group: total})], newest day first."""
        days = {}
        for day, group, total in self._read("SELECT day, group_name, total FROM daily_count ORDER BY day DESC"):
            days.setdefault(day, {})[group] = total
        return list(days.items())
