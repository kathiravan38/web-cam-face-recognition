"""Runs the background threads with a pretend camera."""
import logging
import time

import numpy as np
import winsound

from facedemo.session import Session, log_error
from facedemo.settings import Tuning
from facedemo.sound import AlertSound
from tests.test_watch import ASHA, RAVI, World


class FakeCamera:
    working = True

    def isOpened(self):
        return self.working

    def read(self):
        time.sleep(0.02)
        return self.working, np.zeros((720, 1280, 3), np.uint8)

    def release(self):
        pass


def wait_for(check, seconds=6):
    end = time.monotonic() + seconds
    while not check() and time.monotonic() < end:
        time.sleep(0.02)
    return check()


def test_live_session_from_start_to_stop(tmp_path):
    world, camera = World(tmp_path), FakeCamera()
    world.engine.people = [ASHA, RAVI]
    session = Session(world.engine, world.store, Tuning(), lambda: camera)
    session.start()
    assert wait_for(lambda: session.alerts.qsize() == 2) and session.sound_on() and session.trouble() is None

    with session.paused():
        world.store.remove_person(world.ids["Ravi"])
    assert wait_for(lambda: sorted(l.text for l in session.labels) == ["Asha", "Unknown"])

    good, world.engine.detect = world.engine.detect, None
    assert wait_for(lambda: "Recognition stopped" in (session.trouble() or ""))
    world.engine.detect = good
    assert wait_for(lambda: session.trouble() is None)

    camera.working = False
    assert wait_for(lambda: "Camera unavailable" in (session.trouble() or ""))
    camera.working = True
    assert wait_for(lambda: session.trouble() is None)
    session.stop()
    assert not session.sound_on() and world.store.visits()[0][3]
    world.store.close()


def test_sound_starts_once_and_stops(tmp_path):
    calls = []
    sound = AlertSound(tmp_path, lambda *a: calls.append(a))
    for on in (True, True, False, False):
        sound.set(on)
    assert len(calls) == 2 and calls[0][1] & winsound.SND_LOOP and calls[1][0] is None


def test_log_never_contains_the_message(caplog):
    try:
        raise ValueError("Asha was here")
    except ValueError as error:
        with caplog.at_level(logging.ERROR):
            log_error("test", error)
    assert "Asha" not in caplog.text and "ValueError" in caplog.text
