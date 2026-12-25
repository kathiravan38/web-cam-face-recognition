"""Time the whole process with 5 made-up faces. No webcam, no photos.

This measures speed only. It says nothing about whether faces are recognised correctly.
"""
import threading
import time

import cv2
import numpy as np
import onnxruntime as ort

from model_speed import FASTFACE, SFACE, YUNET, measure, session

FACES = 5


def read_varint(data, pos):
    value = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, pos
        shift += 7


def write_varint(value):
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    out.append(value)
    return bytes(out)


def fields(data):
    """Yield (field number, raw bytes including tag, content) from a protobuf message."""
    pos = 0
    while pos < len(data):
        start = pos
        tag, pos = read_varint(data, pos)
        if tag & 7 == 0:
            _, pos = read_varint(data, pos)
            content = b""
        elif tag & 7 == 2:
            size, pos = read_varint(data, pos)
            content = data[pos:pos + size]
            pos += size
        else:
            pos += {1: 8, 5: 4}[tag & 7]
            content = b""
        yield tag >> 3, data[start:pos], content


def sface_bytes():
    """SFace lists its weights as inputs, which stops ONNX Runtime optimising it.

    Keep only the real input ("data"), in memory. The weights and the file are unchanged.
    """
    model = open(SFACE, "rb").read()
    out = []
    for number, raw, content in fields(model):
        if number == 7:  # the graph
            graph = b"".join(r for n, r, c in fields(content)
                             if n != 11 or next(x for k, _, x in fields(c) if k == 1) == b"data")
            raw = b"\x3a" + write_varint(len(graph)) + graph
        out.append(raw)
    return b"".join(out)


def made_up_faces():
    """Five face rows in YuNet's format: box, eyes, nose, mouth corners, score."""
    rows = []
    for i in range(FACES):
        x, y, w, h = 60 + i * 240, 250, 60, 75
        points = [(.3, .4), (.7, .4), (.5, .6), (.35, .8), (.65, .8)]
        rows.append([x, y, w, h] + [v for a, b in points for v in (x + a * w, y + b * h)] + [.95])
    return np.array(rows, np.float32)


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    picture = cv2.GaussianBlur(rng.integers(0, 255, (720, 1280, 3), np.uint8), (0, 0), 5)
    rows = made_up_faces()
    known = rng.normal(size=(50 * 5, 128)).astype(np.float32)
    known /= np.linalg.norm(known, axis=1, keepdims=True)

    aligner = cv2.FaceRecognizerSF.create(SFACE, "")
    fast = session(sface_bytes(), 6)
    crop = aligner.alignCrop(picture, rows[0])
    expected = aligner.feature(crop)[0]
    tensor = cv2.dnn.blobFromImage(crop, 1, (112, 112), (0, 0, 0), True, False)
    actual = fast.run(None, {"data": tensor})[0][0]
    print(f"Optimised SFace similarity to original: {expected @ actual / np.linalg.norm(expected) / np.linalg.norm(actual):.6f}")
    for threads in (2, 4, 6):
        s = session(sface_bytes(), threads)
        measure(f"Optimised SFace, {threads} threads", lambda: s.run(None, {"data": tensor}))
    yunet = session(YUNET, 6)
    entry = yunet.get_inputs()[0]
    print("YuNet input:", entry.name, entry.shape)
    blank = np.zeros([v if isinstance(v, int) else 1 for v in entry.shape], np.float32)
    measure("YuNet in ONNX Runtime, 6 threads", lambda: yunet.run(None, {entry.name: blank}))
    groups = session(FASTFACE, 4)

    # A light stand-in for the app window: prepare a picture for the screen 30 times a second.
    stop = threading.Event()

    def window():
        while not stop.wait(1 / 30):
            cv2.cvtColor(cv2.resize(picture, (960, 540)), cv2.COLOR_BGR2RGB)

    threading.Thread(target=window, daemon=True).start()

    def original(row):
        return aligner.feature(aligner.alignCrop(picture, row))[0]

    def optimised(row):
        blob = cv2.dnn.blobFromImage(aligner.alignCrop(picture, row), 1, (112, 112), (0, 0, 0), True, False)
        return fast.run(None, {"data": blob})[0][0]

    def step(detector, size, embed, faces, guesses=0):
        small = picture if size == (1280, 720) else cv2.resize(picture, size, interpolation=cv2.INTER_AREA)
        detector.detect(small)
        for row in rows[:faces]:
            number = embed(row)
            (known @ (number / np.linalg.norm(number))).argmax()
        for row in rows[:guesses]:
            face = cv2.resize(aligner.alignCrop(picture, row), (128, 128))
            groups.run(None, {"image": cv2.dnn.blobFromImage(face, 1 / 255, swapRB=True)})

    for name, size, embed, seconds in (
        ("Current plan 1280x720", (1280, 720), original, 5),
        ("Optimised 1280x720", (1280, 720), optimised, 5),
        ("Optimised 960x540", (960, 540), optimised, 12),
        ("Optimised 640x360", (640, 360), optimised, 12),
    ):
        detector = cv2.FaceDetectorYN.create(YUNET, "", size)
        measure(f"{name}: 5 new faces", lambda: step(detector, size, embed, 5), seconds)
    measure("640x360: 5 faces + 5 group guesses", lambda: step(detector, size, embed, 5, 5), 3)
    measure("640x360: already named, 1 recheck", lambda: step(detector, size, embed, 1), 3)
    stop.set()
