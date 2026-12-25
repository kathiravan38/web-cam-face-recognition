"""Final comparison at full speed, taking turns. 5 made-up faces, no webcam, no photos.

Alert time: a person may appear just after a picture was taken, so allow 4 rounds for 3 matching pictures.
"""
import time

import cv2
import numpy as np

import fair_speed as f
from model_speed import FASTFACE, session
from power_check import full_speed

groups = session(FASTFACE, 4)


def guess_groups():
    for row in f.rows:
        face = cv2.resize(f.aligner.alignCrop(f.picture, row), (128, 128))
        groups.run(None, {"image": cv2.dnn.blobFromImage(face, 1 / 255, swapRB=True)})


if __name__ == "__main__":
    full_speed(True)
    options = dict(f.OPTIONS)
    d = options["D all ONNX Runtime, 640"]
    options["D + group guess for all 5"] = lambda: (d(), guess_groups())
    for run in options.values():
        run()
    log = {name: [] for name in options}
    end = time.perf_counter() + 40
    while time.perf_counter() < end:
        for name, run in options.items():
            log[name].append(f.timed(run))
    for name, times in log.items():
        f.show(name, times)
        print(f"    4 rounds at the slow end: {4 * np.percentile(times, 95):.0f} ms")
