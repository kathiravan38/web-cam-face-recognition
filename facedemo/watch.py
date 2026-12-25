"""Decides who is in view, when a visit starts and ends, and what is counted.

It has no threads and reads no clock, so tests can run it exactly like the live app.
Times called "tick" always move forward; "now" is the date and time that is saved.
"""
from collections import Counter, deque
from dataclasses import dataclass, field

import numpy as np

from .engine import crop, to_jpeg
from .settings import AWAY, COUNT_AFTER, SOUND_AFTER

UNKNOWN = "unknown"
CHECKING = "checking"
VOTES, NEEDED = 5, 3
VOTE_LIFE = 1.5    # seconds; older votes do not count
LOST_AFTER = 0.6   # seconds a face may be missed before it is treated as gone
GUESSES = 5


@dataclass
class Alert:
    person_id: int
    name: str
    now: object
    delay: float  # seconds since the face was first clear


@dataclass
class Label:
    box: tuple
    who: object  # a person_id, UNKNOWN or CHECKING
    text: str
    score: float


@dataclass(eq=False)  # two tracks are the same only if they are the same object
class Track:
    box: np.ndarray
    first: float
    first_now: object
    last: float
    votes: deque = field(default_factory=lambda: deque(maxlen=VOTES))  # (tick, person_id or UNKNOWN)
    who: object = CHECKING
    total: np.ndarray = None  # sum of the face numbers seen so far
    frames: int = 0
    clear: float = None
    guesses: list = field(default_factory=list)
    counted: bool = False
    score: float = 0.0

    def average(self):
        return self.total / np.linalg.norm(self.total)


@dataclass
class Visit:
    visit_id: int
    last: float
    last_now: object


@dataclass
class Ghost:
    """A face that left. Held in memory only, for at most 30 seconds."""
    numbers: np.ndarray
    last: float
    counted_as_unknown: bool


def overlap(a, b):
    width = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    height = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    both = max(0.0, width) * max(0.0, height)
    return both / (a[2] * a[3] + b[2] * b[3] - both)


def choose_group(guesses, tuning):
    """Male, female, boy or girl from several (age, chance of male) guesses, or "not_sure"."""
    if len(guesses) < 3:
        return "not_sure"
    ages, male = np.array(guesses).T
    age, chance = float(np.median(ages)), float(male.mean())
    low, high = tuning.unsure_age
    if max(chance, 1 - chance) < tuning.gender_sure or low < age < high or ages.std() > 10:
        return "not_sure"
    if age < tuning.child_below:
        return "boy" if chance > 0.5 else "girl"
    return "male" if chance > 0.5 else "female"


class Watch:
    def __init__(self, engine, store, tuning, on_alert, on_problem=lambda text: None):
        self.engine, self.store, self.tuning = engine, store, tuning
        self.on_alert, self.on_problem = on_alert, on_problem
        self.tracks, self.ghosts, self.visits = [], [], {}
        self.last_known = None
        self.on_scores = None  # used by calibration only
        self.reload()

    def reload(self):
        """Read the known list again after a change."""
        faces = self.store.faces()
        self.owners = np.array([i for i, rows in faces.items() for _ in rows], int)
        self.known = np.concatenate(list(faces.values())) if faces else np.zeros((0, 128), np.float32)
        self.names, self.groups = self.store.shown_names(), self.store.groups()
        for person_id in [i for i in self.visits if i not in self.names]:
            del self.visits[person_id]
        for track in self.tracks:
            track.votes.clear()
            track.who = CHECKING

    def sound_on(self, tick):
        return self.last_known is not None and tick - self.last_known <= SOUND_AFTER

    # One picture

    def see(self, picture, tick, now):
        faces = sorted(self.engine.detect(picture), key=lambda f: -f[2])
        for track, face in self._follow(faces, tick, now):
            self._vote(track, picture, face, tick)
        self._one_track_per_person()
        for track in self.tracks:
            if track.last != tick:
                continue
            if isinstance(track.who, int):
                self._known(track, picture, tick, now)
            elif track.who == UNKNOWN and not track.counted:
                if len(track.guesses) < GUESSES and track.box[2] >= self.tuning.min_group_face:
                    track.guesses.append(self.engine.guess(picture, track.box))
                if tick - track.first >= COUNT_AFTER:
                    self._count_unknown(track, tick)
        labels = [Label(tuple(float(v) for v in t.box[:4]), t.who, self._text(t.who), t.score)
                  for t in self.tracks if t.last == tick]
        self.pass_time(tick)
        return labels

    def _text(self, who):
        return self.names.get(who, "Unknown") if who != CHECKING else "Checking..."

    def _follow(self, faces, tick, now):
        """Link each face to the one seen at the same place a moment ago."""
        pairs = sorted(((overlap(t.box, f), i, j) for i, t in enumerate(self.tracks) for j, f in enumerate(faces)),
                       reverse=True)
        linked, used = {}, set()
        for amount, i, j in pairs:
            if amount >= 0.3 and i not in used and j not in linked:
                linked[j] = self.tracks[i]
                used.add(i)
        result = []
        for j, face in enumerate(faces):
            track = linked.get(j)
            if track is None:
                track = Track(face, tick, now, tick)
                self.tracks.append(track)
            track.box, track.last = face, tick
            result.append((track, face))
        # When two faces cross, a name could jump to the wrong person, so decide again.
        for a, (one, _) in enumerate(result):
            for other, _ in result[a + 1:]:
                if overlap(one.box, other.box) > 0.1:
                    for track in (one, other):
                        track.votes.clear()
                        track.who = CHECKING
        return result

    def _vote(self, track, picture, face, tick):
        numbers = self.engine.numbers(picture, face)
        track.total = numbers if track.total is None else track.total + numbers
        track.frames += 1
        vote, track.score = UNKNOWN, 0.0
        if len(self.known):
            scores = self.known @ numbers
            best = scores.argmax()
            others = scores[self.owners != self.owners[best]]
            second = float(others.max()) if len(others) else -1.0
            track.score = float(scores[best])
            if self.on_scores:
                self.on_scores(int(self.owners[best]), track.score, second, float(face[2]))
            if (face[2] >= self.tuning.min_face and track.score >= self.tuning.threshold
                    and track.score - second >= self.tuning.lead):
                vote = int(self.owners[best])
        if track.clear is None and face[2] >= self.tuning.min_face:
            track.clear = tick
        track.votes.append((tick, vote))
        while tick - track.votes[0][0] > VOTE_LIFE:
            track.votes.popleft()
        if len(track.votes) >= NEEDED:
            winner, count = Counter(v for _, v in track.votes).most_common(1)[0]
            track.who = winner if count >= NEEDED else UNKNOWN
        elif track.who == UNKNOWN:
            track.who = CHECKING

    def _one_track_per_person(self):
        """Nobody can be in two places: the better match keeps the name."""
        best = {}
        for track in sorted(self.tracks, key=lambda t: (t.last, t.score), reverse=True):
            if isinstance(track.who, int) and best.setdefault(track.who, track) is not track:
                track.who = UNKNOWN

    # Visits by known people

    def _known(self, track, picture, tick, now):
        visit = self.visits.get(track.who)
        self.last_known = tick
        if visit is None:
            self.on_alert(Alert(track.who, self._text(track.who), now, tick - (track.clear or track.first)))
            visit_id = self._save(lambda: self.store.arrive(track.who, now, to_jpeg(crop(picture, track.box, 0.1))),
                                  "Picture not saved. Check the free disk space.")
            visit = self.visits[track.who] = Visit(visit_id, tick, now)
            if not track.counted and not self._ghost(track, tick, unknown_only=True):
                self._add_one(now.date(), self.groups[track.who])
        track.counted = True
        visit.last, visit.last_now = tick, now

    def _end_visit(self, person_id):
        visit = self.visits.pop(person_id)
        if visit.visit_id is not None:
            self._save(lambda: self.store.leave(visit.visit_id, visit.last_now), "Leaving time not saved.")

    # Counting

    def _ghost(self, track, tick, unknown_only=False):
        face = track.average()
        return any(tick - g.last <= AWAY and face @ g.numbers >= self.tuning.threshold
                   and (g.counted_as_unknown or not unknown_only) for g in self.ghosts)

    def _count_unknown(self, track, tick):
        if not self._ghost(track, tick):
            self._add_one(track.first_now.date(), choose_group(track.guesses, self.tuning))
        track.counted = True

    def _add_one(self, day, group):
        self._save(lambda: self.store.count(day, group), "Count not saved. Check the free disk space.")

    def _save(self, action, problem):
        for attempt in range(2):
            try:
                return action()
            except Exception:  # keep watching and alerting even when saving fails
                if attempt:
                    self.on_problem(problem)
        return None

    # Time passing

    def pass_time(self, tick):
        """Handle people who have left. Also called when there is no picture."""
        for track in [t for t in self.tracks if tick - t.last > LOST_AFTER]:
            self._finish(track, tick)
        self.ghosts = [g for g in self.ghosts if tick - g.last <= AWAY]
        for person_id in [i for i, v in self.visits.items() if tick - v.last > AWAY]:
            self._end_visit(person_id)

    def _finish(self, track, tick):
        self.tracks.remove(track)
        if track.frames < NEEDED:
            return  # too brief to be a person
        if track.who == UNKNOWN and not track.counted:
            self._count_unknown(track, tick)
        was_unknown = track.counted and not isinstance(track.who, int)
        self.ghosts.append(Ghost(track.average(), track.last, was_unknown))

    def close(self):
        """Stop was pressed: finish everything and forget all faces."""
        for track in list(self.tracks):
            self._finish(track, track.last)
        for person_id in list(self.visits):
            self._end_visit(person_id)
        self.ghosts.clear()
        self.last_known = None
