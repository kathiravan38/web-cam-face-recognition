"""Runs the camera and the recognition in the background."""
import logging
import queue
import threading
import time
from contextlib import contextmanager
from datetime import datetime

import cv2

from .settings import FRAME, STALE
from .watch import Watch

log = logging.getLogger("facedemo")


def log_error(where, error):
    """Only the kind of error and the code line: never names, pictures or face data."""
    trace = error.__traceback__
    while trace and trace.tb_next:
        trace = trace.tb_next
    line = f"{trace.tb_frame.f_code.co_name}:{trace.tb_lineno}" if trace else "?"
    log.error("%s: %s at %s", where, type(error).__name__, line)


class Camera(threading.Thread):
    """Keeps only the newest picture from the webcam."""

    def __init__(self, open_source=None):
        super().__init__(daemon=True, name="camera")
        self._open = open_source or self._webcam
        self._stop_now = threading.Event()
        self.newest = None  # (number, picture, tick, now)

    @staticmethod
    def _webcam():
        source = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        source.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        source.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME[0])
        source.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME[1])
        source.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return source

    def run(self):
        number = 0
        while not self._stop_now.is_set():
            source = None
            try:
                source = self._open()
                failed = 0
                while source.isOpened() and failed < 30 and not self._stop_now.is_set():
                    ok, picture = source.read()
                    if not ok or picture is None:
                        failed += 1
                        self._stop_now.wait(0.03)
                        continue
                    failed = 0
                    if picture.shape[1::-1] != FRAME:
                        picture = cv2.resize(picture, FRAME)
                    number += 1
                    self.newest = (number, picture, time.monotonic(), datetime.now().astimezone())
            except Exception as error:
                log_error("camera", error)
            finally:
                if source is not None:
                    source.release()
            self._stop_now.wait(1)  # then try the camera again

    def stop(self):
        self._stop_now.set()


class Session:
    """One watching session, from Start to Stop."""

    def __init__(self, engine, store, tuning, open_source=None):
        self.alerts = queue.Queue()  # every alert waits here until it is shown
        self.problems = queue.Queue()
        self.watch = Watch(engine, store, tuning, self.alerts.put, self.problems.put)
        self.camera = Camera(open_source)
        self.labels, self.labelled_at = [], None
        self.recognition_failed = False
        self._lock = threading.Lock()
        self._stop_now = threading.Event()
        self._worker = threading.Thread(target=self._run, daemon=True, name="recognition")
        self.started = time.monotonic()

    def start(self):
        self.camera.start()
        self._worker.start()

    def _run(self):
        done = 0
        while not self._stop_now.is_set():
            newest = self.camera.newest
            try:
                with self._lock:
                    if newest is None or newest[0] == done:
                        self.watch.pass_time(time.monotonic())
                    else:
                        done, picture, tick, now = newest
                        self.labels = self.watch.see(picture, tick, now)
                        self.labelled_at = time.monotonic()
                        self.recognition_failed = False
            except Exception as error:
                log_error("recognition", error)
                self.recognition_failed = True
                self._stop_now.wait(0.5)
            self._stop_now.wait(0.005)  # also lets the window take the lock

    @contextmanager
    def paused(self):
        """Hold recognition while the known list changes, then use the new list."""
        with self._lock:
            try:
                yield
            finally:
                self.watch.reload()
                self.labels = []

    def sound_on(self):
        return self.watch.sound_on(time.monotonic())

    def trouble(self):
        """What is wrong right now, in words for the operator, or None."""
        tick = time.monotonic()
        if tick - self.started < 6 and self.camera.newest is None:
            return None  # still starting
        if self.camera.newest is None or tick - self.camera.newest[2] > STALE:
            return "Camera unavailable. Check that no other app is using it."
        if self.recognition_failed or tick - (self.labelled_at or self.started) > STALE + 4 * (self.labelled_at is None):
            return "Recognition stopped. People are not being checked."
        return None

    def stop(self):
        self._stop_now.set()
        self.camera.stop()
        if self._worker.is_alive():
            self._worker.join(5)
        with self._lock:
            self.watch.close()
        self.camera.join(3)
