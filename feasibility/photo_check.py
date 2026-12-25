"""Do photos of one person match, and photos of different people not match?

Photos are named name_1.jpg, name_2.jpg. Usage: photo_check.py <photo folder>
"""
import itertools
import sys
from pathlib import Path

import cv2
import numpy as np

from model_speed import SFACE, YUNET

THRESHOLD = 0.363  # OpenCV's published value for SFace
sface = cv2.FaceRecognizerSF.create(SFACE, "")


def read(path):
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def find(picture):
    height, width = picture.shape[:2]
    faces = cv2.FaceDetectorYN.create(YUNET, "", (width, height), 0.8).detect(picture)[1]
    return [] if faces is None else faces


def number(picture, face):
    n = sface.feature(sface.alignCrop(picture, face))[0]
    return n / np.linalg.norm(n)


if __name__ == "__main__":
    full, small = {}, {}
    for path in sorted(Path(sys.argv[1]).iterdir()):
        if path.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        picture = read(path)
        faces = find(picture)
        print(f"{path.name}: {len(faces)} face(s)", [f"{f[2]:.0f} px wide, sure {f[-1]:.2f}" for f in faces])
        if len(faces) != 1:
            continue
        full[path.stem] = number(picture, faces[0])
        for wide in (70, 45, 30):
            scale = wide / faces[0][2]
            shrunk = cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            # Plain border, so the small picture is not mostly face as a camera view never is.
            shrunk = cv2.copyMakeBorder(shrunk, 80, 80, 80, 80, cv2.BORDER_CONSTANT, value=(110, 110, 110))
            found = find(shrunk)
            small[path.stem, wide] = number(shrunk, found[0]) if len(found) == 1 else None

    def person(stem):
        return stem.rsplit("_", 1)[0]

    print("\nPhoto against photo")
    for a, b in itertools.combinations(full, 2):
        score = float(full[a] @ full[b])
        same = person(a) == person(b)
        print(f"  {a} / {b}: {score:.3f}  expected {'SAME' if same else 'DIFFERENT'}  {'ok' if (score >= THRESHOLD) == same else 'WRONG'}")

    print("\nSmall (far away) face against the other full-size photos")
    for (a, wide), n in small.items():
        if n is None:
            print(f"  {a} at {wide} px: face not found")
            continue
        same = max((float(n @ full[b]) for b in full if b != a and person(b) == person(a)), default=float("nan"))
        other = max((float(n @ full[b]) for b in full if person(b) != person(a)), default=float("nan"))
        print(f"  {a} at {wide} px: same person {same:.3f}, best other {other:.3f}  {'ok' if same >= THRESHOLD > other else 'WRONG'}")
