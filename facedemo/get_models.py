"""Download the three model files once: python -m facedemo.get_models"""
import hashlib
import sys
import urllib.request
from pathlib import Path

from .engine import FASTFACE, FILES, SFACE, YUNET
from .settings import MODELS

ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models"
SOURCES = {
    YUNET: f"{ZOO}/face_detection_yunet/{YUNET}",
    SFACE: f"{ZOO}/face_recognition_sface/{SFACE}",
    FASTFACE: "https://huggingface.co/iFurySt/fastface/resolve/15240f03bb257385305e5985e04e6d2477a242fa/"
              "models/fastface-large-128/model_fp32.onnx",
}


def main(folder=MODELS):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = folder / name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
            print(f"Already here: {name}")
            continue
        print(f"Downloading {name}...", flush=True)
        with urllib.request.urlopen(SOURCES[name], timeout=60) as answer:
            data = answer.read()
        if hashlib.sha256(data).hexdigest() != expected:
            sys.exit(f"The downloaded file is not the expected one, so it was not saved: {name}")
        path.write_bytes(data)
    print("All models are ready.")


if __name__ == "__main__":
    main()
