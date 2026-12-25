"""Every number that controls how the app behaves, in one place."""
import json
from dataclasses import dataclass, fields
from pathlib import Path

MODELS = Path(__file__).resolve().parent.parent / "models"
# Inside the Windows user's own folder, so other Windows users cannot open it.
DATA = Path.home() / "FaceRecognitionDemo"

GROUPS = ("male", "female", "boy", "girl")
COUNT_GROUPS = GROUPS + ("not_sure",)
GROUP_NAMES = {"male": "Male", "female": "Female", "boy": "Boy", "girl": "Girl", "not_sure": "Not sure"}

MAX_PEOPLE = 50
MIN_PHOTOS, MAX_PHOTOS = 2, 5

FRAME = (1280, 720)
AWAY = 30.0         # seconds out of view before a visit ends
SOUND_AFTER = 10.0  # seconds the sound goes on after the last known person leaves
COUNT_AFTER = 5.0   # seconds before an unknown person is counted
STALE = 2.0         # seconds without news before the app says something is wrong


@dataclass
class Tuning:
    """Recognition settings. The calibrate command may replace threshold and lead."""
    threshold: float = 0.363  # OpenCV's published value for SFace
    lead: float = 0.05        # how far the best person must be ahead of the second
    min_face: int = 36        # pixels; smaller faces are always "Unknown"
    min_group_face: int = 48  # pixels; smaller faces are counted as "not sure"
    gender_sure: float = 0.75
    child_below: float = 13
    unsure_age: tuple = (11, 15)  # estimates between these are too close to 13 to call

    @classmethod
    def load(cls, folder):
        path = Path(folder) / "settings.json"
        if not path.exists():
            return cls()
        saved = json.loads(path.read_text("utf-8"))
        allowed = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in saved.items() if k in allowed})

    def save(self, folder):
        text = json.dumps({"threshold": self.threshold, "lead": self.lead}, indent=2)
        (Path(folder) / "settings.json").write_text(text, "utf-8")
