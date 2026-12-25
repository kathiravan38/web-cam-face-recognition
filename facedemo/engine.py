"""Runs the three models: find faces, turn a face into numbers, estimate age and gender."""
import ctypes
import hashlib
import io
import threading
from ctypes import wintypes

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from .settings import MODELS

FILES = {
    "face_detection_yunet_2023mar.onnx": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "face_recognition_sface_2021dec.onnx": "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    "fastface-large-128.onnx": "359532121277eed67423c91b1b68eb45fbb80e2f6172ce0605da423afc6dced8",
}
YUNET, SFACE, FASTFACE = FILES
MODEL_NAME = "sface_2021dec"
# FastFace was trained with these colour adjustments and 20% extra space around the face.
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)
MARGIN = 0.2


class ModelError(Exception):
    """A model file cannot be used. The message is safe to show."""


class PhotoError(Exception):
    """A chosen photo cannot be used. The message is safe to show."""


def ask_for_full_speed():
    """Ask Windows not to slow this program down to save power. Affects this program only."""
    class Throttling(ctypes.Structure):
        _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    state = Throttling(1, 1, 0)
    return bool(kernel.SetProcessInformation(kernel.GetCurrentProcess(), 4, ctypes.byref(state), ctypes.sizeof(state)))


def _varint(data, pos):
    value = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, pos
        shift += 7


def _fields(data):
    """(field number, all bytes, content) for each part of a protobuf message."""
    pos = 0
    while pos < len(data):
        start = pos
        tag, pos = _varint(data, pos)
        content = b""
        if tag & 7 == 0:
            _, pos = _varint(data, pos)
        elif tag & 7 == 2:
            size, pos = _varint(data, pos)
            content = data[pos:pos + size]
            pos += size
        else:
            pos += {1: 8, 5: 4}[tag & 7]
        yield tag >> 3, data[start:pos], content


def without_weight_inputs(model):
    """SFace lists its weights as inputs, which makes it about five times slower.

    This keeps only the real input, "data". The weights and the file stay the same.
    """
    out = []
    for number, raw, content in _fields(model):
        if number == 7:  # the graph
            graph = b"".join(part for n, part, c in _fields(content)
                             if n != 11 or next(x for k, _, x in _fields(c) if k == 1) == b"data")
            size, length = len(graph), bytearray()
            while size > 127:
                length.append(size & 127 | 128)
                size >>= 7
            raw = b"\x3a" + bytes(length) + bytes([size]) + graph
        out.append(raw)
    return b"".join(out)


def open_photo(path):
    """A photo as OpenCV wants it, turned the right way up and at most 1280 pixels long."""
    try:
        with Image.open(path) as photo:
            photo = ImageOps.exif_transpose(photo).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise PhotoError("This file could not be opened. Use a JPG or PNG photo.") from None
    photo.thumbnail((1280, 1280))
    return cv2.cvtColor(np.asarray(photo), cv2.COLOR_RGB2BGR)


def to_jpeg(picture, quality=90):
    """JPEG bytes with no hidden details, such as the place a photo was taken."""
    out = io.BytesIO()
    Image.fromarray(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)).save(out, "JPEG", quality=quality)
    return out.getvalue()


def crop(picture, face, margin):
    x, y, w, h = face[:4]
    height, width = picture.shape[:2]
    left, top = int(max(0, x - w * margin)), int(max(0, y - h * margin))
    right, bottom = int(min(width, x + w * (1 + margin))), int(min(height, y + h * (1 + margin)))
    return picture[top:max(bottom, top + 1), left:max(right, left + 1)]


class Engine:
    def __init__(self, folder=MODELS):
        data = {}
        for name, expected in FILES.items():
            path = folder / name
            if not path.exists():
                raise ModelError(f"A model file is missing: {name}")
            data[name] = path.read_bytes()
            if hashlib.sha256(data[name]).hexdigest() != expected:
                raise ModelError(f"A model file is damaged or was changed: {name}")
        self._lock = threading.Lock()  # one face job at a time
        self._detector = cv2.FaceDetectorYN.create(str(folder / YUNET), "", (320, 320), 0.8)
        self._aligner = cv2.FaceRecognizerSF.create(str(folder / SFACE), "")
        self._sface = self._session(without_weight_inputs(data[SFACE]))
        self._fastface = self._session(data[FASTFACE])

    @staticmethod
    def _session(model):
        options = ort.SessionOptions()
        options.log_severity_level = 3
        options.intra_op_num_threads = 4
        return ort.InferenceSession(model, options, providers=["CPUExecutionProvider"])

    def detect(self, picture):
        """Rows of box, five face points and certainty."""
        with self._lock:
            self._detector.setInputSize(picture.shape[1::-1])
            faces = self._detector.detect(picture)[1]
        return [] if faces is None else list(faces)

    def numbers(self, picture, face):
        """128 numbers for one face, scaled so that a dot product gives the match score."""
        with self._lock:
            blob = cv2.dnn.blobFromImage(self._aligner.alignCrop(picture, face), 1, (112, 112), (0, 0, 0), True, False)
            result = self._sface.run(None, {"data": blob})[0][0]
        return result / np.linalg.norm(result)

    def guess(self, picture, face):
        """(estimated age, chance of male)"""
        small = cv2.resize(crop(picture, face, MARGIN), (128, 128), interpolation=cv2.INTER_AREA)
        colours = (cv2.cvtColor(small, cv2.COLOR_BGR2RGB).astype(np.float32) / 255 - MEAN) / STD
        with self._lock:
            gender, age = self._fastface.run(["gender_logits", "age"], {"image": colours.transpose(2, 0, 1)[None]})
        odds = np.exp(gender[0] - gender[0].max())
        return float(age[0]), float(odds[1] / odds.sum())

    def one_face(self, picture):
        """The only face in a photo, or a PhotoError that says why it cannot be used."""
        faces = self.detect(picture)
        scale = 1.0
        if not faces:  # very large faces are easier to find in a smaller picture
            scale = 480 / max(picture.shape[:2])
            if scale < 1:
                faces = self.detect(cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA))
        if not faces:
            raise PhotoError("No clear face was found.")
        if len(faces) > 1:
            raise PhotoError("More than one face was found. Use a photo of this person alone.")
        face = faces[0].copy()
        if scale < 1:
            face[:14] /= scale
        if face[2] < 40:
            raise PhotoError("The face is too small. Use a closer photo.")
        return face
