"""Live webcam test. Shows names on faces. Saves no pictures, video or face data.

Usage: live_check.py <photo folder> [--seconds 120] [--picture file.jpg]
Press Q or Esc in the window to stop early.
"""
import argparse
import queue
import threading
import time
import winsound
from collections import Counter, deque
from pathlib import Path

import cv2
import numpy as np

from full_speed import sface_bytes
from model_speed import YUNET, session
from photo_check import THRESHOLD, find, number, read, sface
from power_check import full_speed

LEAD = 0.05  # the best person must beat the second best by this much
SIZE = (1280, 720)
AWAY = 30  # seconds out of view before the same person is announced again
TITLE = "Face recognition test - press Q to stop"


def load_known(folder):
    people = {}
    for path in sorted(Path(folder).iterdir()):
        if path.suffix.lower() in (".jpg", ".jpeg", ".png"):
            picture = read(path)
            faces = find(picture)
            if len(faces) == 1:
                people.setdefault(path.stem.rsplit("_", 1)[0], []).append(number(picture, faces[0]))
    return people


def overlap(a, b):
    width = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    height = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    both = max(0, width) * max(0, height)
    return both / (a[2] * a[3] + b[2] * b[3] - both)


def play_alerts(waiting):
    """Play one sound per alert, in order, without holding up the camera."""
    while True:
        name = waiting.get()
        try:
            winsound.Beep(880, 250)
            winsound.Beep(1175, 400)
            print(f"      sound played for {name}", flush=True)
        except RuntimeError as error:
            print(f"      SOUND FAILED for {name}: {error}", flush=True)
        waiting.task_done()


def main():
    options = argparse.ArgumentParser()
    options.add_argument("folder")
    options.add_argument("--seconds", type=float, default=120)
    options.add_argument("--picture", help="use this picture instead of the webcam")
    options = options.parse_args()

    full_speed(True)
    known = load_known(options.folder)
    print("Known people:", {name: len(photos) for name, photos in known.items()}, flush=True)
    fast = session(sface_bytes(), 4)
    detector = cv2.FaceDetectorYN.create(YUNET, "", SIZE, 0.8)

    if options.picture:
        still = cv2.copyMakeBorder(read(options.picture), 0, 0, 200, 200, cv2.BORDER_CONSTANT)
        still = cv2.resize(still, SIZE)
        grab = lambda: (True, still.copy())
        camera = None
    else:
        camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, SIZE[0])
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, SIZE[1])
        camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not camera.isOpened():
            raise SystemExit("The webcam could not be opened. Is another app using it?")
        print(f"Webcam picture: {camera.get(3):.0f}x{camera.get(4):.0f}", flush=True)
        grab = camera.read

    cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(TITLE, 960, 540)
    cv2.setWindowProperty(TITLE, cv2.WND_PROP_TOPMOST, 1)

    waiting = queue.Queue()
    threading.Thread(target=play_alerts, args=(waiting,), daemon=True).start()
    last_seen, banners, delays = {}, [], []
    tracks, work, confirm, seen, missed = [], [], [], [], 0
    begin = report = time.perf_counter()
    try:
        while time.perf_counter() - begin < options.seconds:
            ok, frame = grab()
            if not ok:
                missed += 1
                if missed > 30:
                    print("The webcam stopped sending pictures.")
                    break
                continue
            missed = 0
            if frame.shape[1::-1] != SIZE:
                frame = cv2.resize(frame, SIZE)
            start = time.perf_counter()
            faces = detector.detect(frame)[1]
            current = []
            for face in ([] if faces is None else faces):
                blob = cv2.dnn.blobFromImage(sface.alignCrop(frame, face), 1, (112, 112), (0, 0, 0), True, False)
                n = fast.run(None, {"data": blob})[0][0]
                n = n / np.linalg.norm(n)
                scores = sorted(((max(float(n @ p) for p in photos), name) for name, photos in known.items()), reverse=True)
                best, name = scores[0]
                second = scores[1][0] if len(scores) > 1 else -1
                vote = name if best >= THRESHOLD and best - second >= LEAD else "Unknown"
                track = max(tracks, key=lambda t: overlap(t["box"], face), default=None)
                if track is None or overlap(track["box"], face) < 0.3:
                    track = {"votes": deque(maxlen=5), "first": start, "label": None}
                else:
                    tracks = [t for t in tracks if t is not track]
                track["box"] = face[:4].copy()
                track["votes"].append(vote)
                winner, count = Counter(track["votes"]).most_common(1)[0]
                if count >= 3:
                    if track["label"] is None:
                        confirm.append(time.perf_counter() - track["first"])
                    track["label"] = winner
                if track["label"] not in (None, "Unknown"):
                    now = time.perf_counter()
                    if now - last_seen.get(track["label"], -AWAY - now) > AWAY:
                        waiting.put(track["label"])
                        banners.append((now + 5, f"ALERT: {track['label']} is here  {time.strftime('%H:%M:%S')}"))
                        delays.append(now - track["first"])
                        print(f"{now - begin:4.1f}s ALERT {track['label']}, {now - track['first']:.2f} s after the face was first seen", flush=True)
                    last_seen[track["label"]] = now
                current.append(track)
                seen.append((track["label"] or "checking", round(float(face[2])), best))
                x, y, w, h = face[:4].astype(int)
                colour = (0, 170, 0) if track["label"] not in (None, "Unknown") else (0, 140, 255)
                cv2.rectangle(frame, (x, y), (x + w, y + h), colour, 2)
                cv2.putText(frame, f"{track['label'] or 'Checking...'}  {best:.2f}  {w}px", (max(x, 5), max(y - 10, 25)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, colour, 2, cv2.LINE_AA)
            tracks = current
            work.append((time.perf_counter() - start) * 1000)
            left = options.seconds - (time.perf_counter() - begin)
            cv2.putText(frame, f"Nothing is saved. {left:.0f} s left. Press Q to stop.", (15, 705),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
            banners = [b for b in banners if b[0] > time.perf_counter()]
            for i, (_, text) in enumerate(banners):
                cv2.rectangle(frame, (0, i * 60), (SIZE[0], i * 60 + 56), (0, 0, 200), -1)
                cv2.putText(frame, text, (20, i * 60 + 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3, cv2.LINE_AA)
            cv2.imshow(TITLE, frame)
            if cv2.waitKey(1) & 0xFF in (27, ord("q"), ord("Q")):
                break
            if time.perf_counter() - report >= 3:
                groups = {}
                for label, width, score in seen:
                    groups.setdefault(label, []).append((width, score))
                print(f"{time.perf_counter() - begin:4.0f}s", {k: f"n={len(v)} width={np.median([w for w, _ in v]):.0f}px score={np.median([s for _, s in v]):.2f}" for k, v in groups.items()} or "no face", flush=True)
                seen, report = [], time.perf_counter()
    finally:
        if camera:
            camera.release()
        cv2.destroyAllWindows()
    total = time.perf_counter() - begin
    waiting.join()
    print(f"Alerts: {len(delays)}" + (f", slowest {max(delays):.2f} s" if delays else ""))
    if work:
        print(f"Pictures: {len(work)} in {total:.0f} s = {len(work) / total:.1f} a second. Work: median {np.median(work):.0f} ms, slowest 5% {np.percentile(work, 95):.0f} ms")
    if confirm:
        print(f"Time to settle on a label: median {np.median(confirm):.2f} s, longest {max(confirm):.2f} s, {len(confirm)} times")


if __name__ == "__main__":
    main()
