"""Compare options fairly by taking turns, so a slowing laptop affects all of them equally.

Times the work for one picture with 5 made-up faces. No webcam, no photos.
Reading YuNet's raw answers in ONNX Runtime still has to be written; it is not included.
"""
import time

import cv2
import numpy as np

from full_speed import made_up_faces, sface_bytes
from model_speed import SFACE, YUNET, session

rng = np.random.default_rng(0)
picture = cv2.GaussianBlur(rng.integers(0, 255, (720, 1280, 3), np.uint8), (0, 0), 5)
rows = made_up_faces()
aligner = cv2.FaceRecognizerSF.create(SFACE, "")
fast_sface = session(sface_bytes(), 4)
fast_yunet = session(YUNET, 4)
detectors = {s: cv2.FaceDetectorYN.create(YUNET, "", s) for s in ((1280, 720), (640, 360))}


def recognise_original():
    for row in rows:
        aligner.feature(aligner.alignCrop(picture, row))


def recognise_fast():
    for row in rows:
        blob = cv2.dnn.blobFromImage(aligner.alignCrop(picture, row), 1, (112, 112), (0, 0, 0), True, False)
        fast_sface.run(None, {"data": blob})


def detect_opencv(size):
    detectors[size].detect(cv2.resize(picture, size, interpolation=cv2.INTER_AREA))


def detect_fast():
    square = np.zeros((640, 640, 3), np.uint8)
    square[:360] = cv2.resize(picture, (640, 360), interpolation=cv2.INTER_AREA)
    fast_yunet.run(None, {"input": cv2.dnn.blobFromImage(square)})


OPTIONS = {
    "A current plan (OpenCV, 1280)": lambda: (detect_opencv((1280, 720)), recognise_original()),
    "B 1280 + fast SFace": lambda: (detect_opencv((1280, 720)), recognise_fast()),
    "C 640 + fast SFace": lambda: (detect_opencv((640, 360)), recognise_fast()),
    "D all ONNX Runtime, 640": lambda: (detect_fast(), recognise_fast()),
}


def timed(run):
    start = time.perf_counter()
    run()
    return (time.perf_counter() - start) * 1000


def show(name, times):
    print(f"{name:<32} median {np.median(times):6.1f}  slowest 5% {np.percentile(times, 95):6.1f} ms  n={len(times)}", flush=True)


if __name__ == "__main__":
    for run in OPTIONS.values():
        run()
    begin = time.perf_counter()
    log = {name: [] for name in OPTIONS}
    while time.perf_counter() - begin < 35:
        for name, run in OPTIONS.items():
            log[name].append((time.perf_counter() - begin, timed(run)))
    for name, items in log.items():
        show(name, [ms for _, ms in items])
        print("    median by 7-second part:", [round(float(np.median([ms for at, ms in items if p * 7 <= at < p * 7 + 7] or [0]))) for p in range(5)])

    # Like the real app: 8 pictures a second with rests between them.
    paced = []
    end = time.perf_counter() + 15
    while time.perf_counter() < end:
        start = time.perf_counter()
        paced.append(timed(OPTIONS["D all ONNX Runtime, 640"]))
        time.sleep(max(0, 1 / 8 - (time.perf_counter() - start)))
    show("D at 8 pictures a second", paced)
