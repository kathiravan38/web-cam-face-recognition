"""Time each model with different settings. Uses random pictures: no webcam, no photos."""
import time
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

MODELS = Path(__file__).resolve().parent.parent / "models"
YUNET = str(MODELS / "face_detection_yunet_2023mar.onnx")
SFACE = str(MODELS / "face_recognition_sface_2021dec.onnx")
FASTFACE = str(MODELS / "fastface-large-128.onnx")


def session(path, threads):
    options = ort.SessionOptions()
    options.log_severity_level = 3  # hide thousands of harmless warnings about SFace
    options.intra_op_num_threads = threads
    return ort.InferenceSession(path, options, providers=["CPUExecutionProvider"])


def measure(label, run, seconds=1.5):
    for _ in range(3):
        run()
    times = []
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        start = time.perf_counter()
        run()
        times.append((time.perf_counter() - start) * 1000)
    print(f"{label:<42} median {np.median(times):6.1f}  slowest 5% {np.percentile(times, 95):6.1f} ms  n={len(times)}", flush=True)


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    face = rng.integers(0, 255, (112, 112, 3), np.uint8)
    default = cv2.getNumThreads()
    print("OpenCV default threads:", default)

    for width, height in ((1280, 720), (960, 540), (640, 360)):
        picture = cv2.GaussianBlur(rng.integers(0, 255, (height, width, 3), np.uint8), (0, 0), 5)
        for threads in (2, 4, default):
            cv2.setNumThreads(threads)
            detector = cv2.FaceDetectorYN.create(YUNET, "", (width, height))
            measure(f"YuNet {width}x{height}, {threads} threads", lambda: detector.detect(picture))

    for threads in (2, 4, default):
        cv2.setNumThreads(threads)
        recogniser = cv2.FaceRecognizerSF.create(SFACE, "")
        measure(f"SFace in OpenCV, {threads} threads", lambda: recogniser.feature(face))
    expected = recogniser.feature(face)[0]

    # The same SFace file in ONNX Runtime: check it gives the same numbers first.
    probe = session(SFACE, 4)
    entry = probe.get_inputs()[0]
    print("SFace input:", entry.name, entry.shape)
    tensor = cv2.dnn.blobFromImage(face, 1, (112, 112), (0, 0, 0), True, False)
    actual = probe.run(None, {entry.name: tensor})[0][0]
    similarity = expected @ actual / (np.linalg.norm(expected) * np.linalg.norm(actual))
    print(f"SFace OpenCV vs ONNX Runtime similarity: {similarity:.6f}")

    age_input = np.zeros((1, 3, 128, 128), np.float32)
    for threads in (1, 2, 4, 6):
        sface = session(SFACE, threads)
        measure(f"SFace in ONNX Runtime, {threads} threads", lambda: sface.run(None, {entry.name: tensor}))
        groups = session(FASTFACE, threads)
        measure(f"FastFace, {threads} threads", lambda: groups.run(None, {"image": age_input}))
