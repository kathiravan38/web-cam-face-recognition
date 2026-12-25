"""How many faces can this laptop find and recognise in one picture?

Builds made-up crowds from the owner's demo photos. No webcam, and nothing is saved.
The crowd repeats a few clear photos, so real crowds will be harder than this.
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from facedemo.engine import Engine, ask_for_full_speed, open_photo

ask_for_full_speed()
engine = Engine()
photos = {}
for path in sorted((Path(__file__).resolve().parent.parent / "face-demo-photos").iterdir()):
    picture = open_photo(path)
    photos.setdefault(path.stem.rsplit("_", 1)[0], []).append((picture, engine.one_face(picture)))
names = list(photos)
known = {n: np.array([engine.numbers(p, f) for p, f in photos[n]]) for n in names}


def crowd(count, wide, size):
    """count faces, each about `wide` pixels across, spread over the picture."""
    canvas = np.full((size[1], size[0], 3), 100, np.uint8)
    columns = int(np.ceil(np.sqrt(count * size[0] / size[1])))
    rows = int(np.ceil(count / columns))
    cell = size[0] // columns, size[1] // rows
    truth = []
    for i in range(count):
        name = names[i % len(names)]
        picture, face = photos[name][i // len(names) % len(photos[name])]
        x, y, w, h = face[:4]
        cut = picture[max(0, int(y - h * .3)):int(y + h * 1.25), max(0, int(x - w * .25)):int(x + w * 1.25)]
        scale = min(wide / w, (cell[0] - 2) / cut.shape[1], (cell[1] - 2) / cut.shape[0])
        cut = cv2.resize(cut, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        left, top = i % columns * cell[0] + (cell[0] - cut.shape[1]) // 2, i // columns * cell[1] + (cell[1] - cut.shape[0]) // 2
        canvas[top:top + cut.shape[0], left:left + cut.shape[1]] = cut
        truth.append((left, top, cut.shape[1], cut.shape[0], name, w * scale))
    # Blur and grain, a little like a real camera.
    canvas = cv2.GaussianBlur(canvas, (0, 0), 0.7)
    noise = np.random.default_rng(1).normal(0, 5, canvas.shape)
    return np.clip(canvas + noise, 0, 255).astype(np.uint8), truth


def middle(run, times=5):
    taken = []
    for _ in range(times):
        start = time.perf_counter()
        result = run()
        taken.append((time.perf_counter() - start) * 1000)
    return result, np.median(taken)


print(f"{'picture':<11}{'people':>7}{'face px':>8}{'found':>7}{'named':>7}{'wrong':>7}{'find ms':>9}{'name ms':>9}{'total ms':>9}")
for size, count, wide in (((1280, 720), 5, 70), ((1280, 720), 20, 60), ((1280, 720), 50, 45), ((1280, 720), 80, 40),
                          ((1920, 1080), 50, 70), ((1920, 1080), 50, 45), ((1920, 1080), 50, 30), ((1920, 1080), 80, 45), ((1920, 1080), 100, 40)):
    picture, truth = crowd(count, wide, size)
    faces, find_ms = middle(lambda: engine.detect(picture))
    numbers, name_ms = middle(lambda: [engine.numbers(picture, f) for f in faces], 3)
    named = wrong = 0
    found = set()
    for face, vector in zip(faces, numbers):
        x, y = face[0] + face[2] / 2, face[1] + face[3] / 2
        here = next((i for i, t in enumerate(truth) if t[0] <= x <= t[0] + t[2] and t[1] <= y <= t[1] + t[3]), None)
        if here is None:
            continue
        found.add(here)
        scores = {n: float((v @ vector).max()) for n, v in known.items()}
        best = max(scores, key=scores.get)
        if scores[best] >= 0.363:
            named += best == truth[here][4]
            wrong += best != truth[here][4]
    actual = np.median([t[5] for t in truth])
    print(f"{size[0]}x{size[1]:<6}{count:>7}{actual:>8.0f}{len(found):>7}{named:>7}{wrong:>7}{find_ms:>9.0f}{name_ms:>9.0f}{find_ms + name_ms:>9.0f}", flush=True)

picture, _ = crowd(50, 45, (1920, 1080))
crops = [cv2.dnn.blobFromImage(engine._aligner.alignCrop(picture, f), 1, (112, 112), (0, 0, 0), True, False) for f in engine.detect(picture)]
for workers in (1, 2, 4):
    with ThreadPoolExecutor(workers) as pool:
        _, ms = middle(lambda: list(pool.map(lambda c: engine._sface.run(None, {"data": c}), crops)), 4)
    print(f"Naming {len(crops)} faces with {workers} at a time: {ms:.0f} ms")
