"""Photo recognition and image similarity.

Two modes, chosen at start-up:
  * models/civic.pt exists  -> your own trained YOLO model (see ml/TRAINING.md)
  * otherwise               -> CLIP with a small trained head (issue_head.json) says what the issue is,
                               and YOLOE-26 finds where it is in the photo
"""
import contextlib
import json
import logging
import threading
from pathlib import Path

from PIL import Image

from . import config

log = logging.getLogger("civic.ai")

# Words YOLOE looks for. They only suggest places; CLIP decides the issue.
PLACES = ["pothole", "hole", "garbage pile", "trash bags", "open manhole", "puddle", "flooded road"]
DETECTABLE = {"pothole", "garbage", "open_manhole", "waterlogging"}
MIN_CONFIDENCE = 0.20  # your own YOLO model
MIN_PLACE = 0.05       # a place YOLOE suggests
MIN_ISSUE = 0.30       # an issue CLIP names
MAX_PLACES = 5

_lock = threading.Lock()
_detector = None
_embedder = None
_clip = None  # (model, preprocess, class names, weight, bias)
_mode = "off"


def load() -> str:
    """Load models once. Never raises: the platform works without AI (manual review)."""
    global _detector, _embedder, _clip, _mode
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
                    detector, mode = YOLO(str(custom)), "custom"
                else:
                    _clip = _load_clip()
                    detector, mode = YOLOE("yoloe-26s-seg.pt"), "trained"
                    detector.set_classes(PLACES)
                    detector.predict(Image.new("RGB", (64, 64)), verbose=False)
                _embedder = YOLO("yolo26n-cls.pt")
                _embedder.embed(Image.new("RGB", (224, 224)), verbose=False)
            _detector, _mode = detector, mode
        except Exception:
            log.exception("AI models could not be loaded; complaints will go to manual review")
            _detector, _embedder, _clip, _mode = None, None, None, "off"
        return _mode


def _load_clip():
    import clip
    import torch

    model, preprocess = clip.load("ViT-B/16", device="cpu", download_root=str(config.MODELS))
    head = json.loads((Path(__file__).parent / "issue_head.json").read_text())
    return model.eval(), preprocess, head["classes"], torch.tensor(head["weight"]), torch.tensor(head["bias"])


def mode() -> str:
    return _mode


def _issues(images: list[Image.Image]) -> list[dict[str, float]]:
    """How likely each issue is, for every image. The likelihoods of one image add up to 1."""
    import torch

    model, preprocess, names, weight, bias = _clip
    # The whole photo is squeezed into a square, so an issue near the edge is not cut off.
    batch = torch.stack([preprocess(i.resize((224, 224), Image.BICUBIC)) for i in images])
    with torch.inference_mode():
        seen = model.encode_image(batch)
        seen = seen / seen.norm(dim=-1, keepdim=True)
        chances = (seen @ weight.T + bias).softmax(-1)
    return [dict(zip(names, row)) for row in chances.tolist()]


def _with_margin(photo: Image.Image, box: list[float], margin: float = 0.15) -> Image.Image:
    x1, y1, x2, y2 = box
    dx, dy = (x2 - x1) * margin, (y2 - y1) * margin
    return photo.crop((int(max(0, x1 - dx) * photo.width), int(max(0, y1 - dy) * photo.height),
                       int(min(1, x2 + dx) * photo.width), int(min(1, y2 + dy) * photo.height)))


def _boxes(result) -> list[tuple[str, float, list[float]]]:
    return [(result.names[int(b.cls)], float(b.conf), [round(float(v), 4) for v in b.xyxyn[0]]) for b in result.boxes]


def detect(path: Path) -> list[dict]:
    """Issues in the photo, most likely first. Box is [x1, y1, x2, y2] as fractions of the image,
    or None when the issue is recognised but its exact place is not."""
    if _detector is None:
        return []
    if _mode == "custom":
        with _lock:
            result = _detector.predict(str(path), conf=MIN_CONFIDENCE, imgsz=640, verbose=False)[0]
        found = [{"issue": name.strip().lower().replace(" ", "_"), "confidence": round(conf, 3), "box": box}
                 for name, conf, box in _boxes(result)]
        return sorted(found, key=lambda d: d["confidence"], reverse=True)[:10]

    photo = Image.open(path).convert("RGB")
    with _lock:
        chances = _issues([photo])[0]
        issues = [k for k in sorted(chances, key=chances.get, reverse=True)
                  if k in DETECTABLE and chances[k] >= MIN_ISSUE]
        if not issues:
            return []
        result = _detector.predict(str(path), conf=MIN_PLACE, imgsz=640, verbose=False)[0]
        places = [box for _, _, box in sorted(_boxes(result), key=lambda b: b[1], reverse=True)
                  if 0.005 < (box[2] - box[0]) * (box[3] - box[1]) < 0.9][:MAX_PLACES]
        looks = _issues([_with_margin(photo, box) for box in places]) if places else []
    found = []
    for issue in issues:
        # the suggested place that looks most like this issue
        fit, box = max(((look[issue], box) for look, box in zip(looks, places)), default=(0, None))
        found.append({"issue": issue, "confidence": round(chances[issue], 3), "box": box if fit >= 0.5 else None})
    return found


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
