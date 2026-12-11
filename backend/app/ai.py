"""YOLO issue detection and image similarity.

Two modes, chosen at start-up:
  * models/civic.pt exists  -> your own trained model (see ml/TRAINING.md)
  * otherwise               -> YOLOE-26 open-vocabulary model, prompted with words
"""
import contextlib
import logging
import threading
from pathlib import Path

from PIL import Image

from . import config

log = logging.getLogger("civic.ai")

# words given to YOLOE -> category key
PROMPTS = {
    "pothole": "pothole",
    "garbage pile": "garbage",
    "trash bags": "garbage",
    "open manhole": "open_manhole",
    "flooded road": "waterlogging",
    "leaking water pipe": "water_leakage",
    "broken street light": "streetlight",
    "cracked road": "road_damage",
}
DETECTABLE = {"pothole", "garbage", "open_manhole", "waterlogging"}
MIN_CONFIDENCE = 0.20

_lock = threading.Lock()
_detector = None
_embedder = None
_mode = "off"


def load() -> str:
    """Load models once. Never raises: the platform works without AI (manual review)."""
    global _detector, _embedder, _mode
    if not config.AI_ENABLED:
        return _mode
    with _lock:
        if _detector is not None:
            return _mode
        try:
            from ultralytics import YOLO, YOLOE

            # Ultralytics downloads weights and the text encoder into the working folder.
            with contextlib.chdir(config.MODELS):
                custom = Path("civic.pt")
                if custom.exists():
                    _detector, _mode = YOLO(str(custom)), "custom"
                else:
                    detector = YOLOE("yoloe-26s-seg.pt")
                    detector.set_classes(list(PROMPTS))
                    detector.predict(Image.new("RGB", (64, 64)), verbose=False)
                    _detector, _mode = detector, "open-vocabulary"
                _embedder = YOLO("yolo26n-cls.pt")
                _embedder.embed(Image.new("RGB", (224, 224)), verbose=False)
        except Exception:
            log.exception("AI models could not be loaded; complaints will go to manual review")
            _detector, _embedder, _mode = None, None, "off"
        return _mode


def mode() -> str:
    return _mode


def detect(path: Path) -> list[dict]:
    """Detections, best first. Box is [x1, y1, x2, y2] as fractions of the image."""
    if _detector is None:
        return []
    with _lock:
        result = _detector.predict(str(path), conf=MIN_CONFIDENCE, imgsz=640, verbose=False)[0]
    found = []
    for box in result.boxes:
        name = result.names[int(box.cls)]
        key = PROMPTS.get(name, name.strip().lower().replace(" ", "_"))
        x1, y1, x2, y2 = (round(float(v), 4) for v in box.xyxyn[0])
        if _mode == "open-vocabulary" and key == "road_damage" and (x2 - x1) * (y2 - y1) > 0.9:
            continue  # "cracked road" matching the whole frame says nothing
        found.append({"issue": key, "confidence": round(float(box.conf), 3), "box": [x1, y1, x2, y2]})
    found.sort(key=lambda d: d["confidence"], reverse=True)
    return found[:10]


def embed(path: Path) -> list[float] | None:
    if _embedder is None:
        return None
    with _lock:
        vector = _embedder.embed(str(path), verbose=False)[0]
    vector = vector / (vector.norm() or 1)
    return [round(float(v), 5) for v in vector]


def similarity(a: list[float] | None, b: list[float] | None) -> float | None:
    if not a or not b or len(a) != len(b):
        return None
    return sum(x * y for x, y in zip(a, b))
