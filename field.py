"""Generate proposals and train on human-reviewed kiosk photos."""
import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
PHOTOS = ROOT / "photos"
WEIGHTS = ROOT / "baseline/kiosk_v02.pt"
DRAFT_WEIGHTS = ROOT / "baseline/draft_best.pt"
CLASSES = (ROOT / "baseline/classes.txt").read_text(encoding="utf-8-sig").splitlines()
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".settings"))


def photo_ids():
    seen = {}
    keys = set()
    result = []
    for path in sorted(PHOTOS.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        key = path.relative_to(PHOTOS)
        if len(key.parts) != 3 or key.parts[0] not in {"train", "val"}:
            raise ValueError(f"Use photos/train/SESSION/file or photos/val/SESSION/file: {key}")
        split, session, _ = key.parts
        if seen.setdefault(session.casefold(), split) != split:
            raise ValueError(f"Session appears in both splits: {session}")
        if key.as_posix().casefold() in keys:
            raise ValueError(f"Duplicate photo path: {key}")
        keys.add(key.as_posix().casefold())
        result.append(key)
    return result


def photo_image(key):
    with Image.open(PHOTOS / key) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record_path(folder, key):
    return ROOT / folder / key.parent / (key.name + ".json")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as tmp:
        json.dump(data, tmp, indent=2, ensure_ascii=False, allow_nan=False)
    os.replace(tmp.name, path)


def load_record(path, key):
    record = json.loads(path.read_text(encoding="utf8"))
    if record["image"] != key.as_posix() or record["sha256"] != digest(PHOTOS / key):
        raise ValueError(f"Image changed since annotation: {key}")
    if not isinstance(record["boxes"], list):
        raise ValueError(f"Invalid boxes: {path}")
    for box in record["boxes"]:
        x1, y1, x2, y2 = box["xyxy"]
        if (box["cls"] not in CLASSES or not all(type(v) in (float, int) and math.isfinite(v) for v in box["xyxy"])
                or not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1)):
            raise ValueError(f"Invalid annotation: {path}")
    return record


def model(weights):
    from ultralytics import YOLO
    detector = YOLO(str(weights))
    if [detector.names[i] for i in range(len(detector.names))] != CLASSES:
        raise ValueError("Class order does not match baseline/classes.txt")
    return detector


def draft(threshold):
    if not 0 < threshold < 1:
        raise ValueError("Threshold must be between 0 and 1")
    detector = model(DRAFT_WEIGHTS)
    rows = []
    for key in photo_ids():
        if record_path("approved", key).exists():
            load_record(record_path("approved", key), key)
            continue
        result = detector.predict(photo_image(key), imgsz=416, conf=threshold, iou=.45,
                                  device="cpu", verbose=False)[0]
        boxes = []
        for box in result.boxes:
            coords = box.xyxyn[0].clamp(0, 1).tolist()
            if coords[0] < coords[2] and coords[1] < coords[3]:
                boxes.append({"cls": CLASSES[int(box.cls.item())], "xyxy": coords,
                              "score": float(box.conf.item())})
        write_json(record_path("drafts", key), {"image": key.as_posix(),
                   "sha256": digest(PHOTOS / key), "boxes": boxes})
        rows.append(boxes)
    counts = {str(t): {"boxes": sum(b["score"] >= t for boxes in rows for b in boxes),
                       "photos_with_boxes": sum(any(b["score"] >= t for b in boxes) for boxes in rows)}
              for t in sorted({threshold, max(threshold, .7)})}
    summary = {"model": DRAFT_WEIGHTS.name, "model_sha256": digest(DRAFT_WEIGHTS),
               "photos_proposed": len(rows), "thresholds": counts}
    write_json(ROOT / "drafts/summary.json", summary)
    print(json.dumps(summary))


def approved_records():
    keys = set(photo_ids())
    items = []
    hashes = set()
    for path in sorted((ROOT / "approved").rglob("*.json")):
        rel = path.relative_to(ROOT / "approved")
        key = rel.with_suffix("")
        if key not in keys:
            raise ValueError(f"Missing approved photo: {key}")
        record = load_record(path, key)
        if record.get("reviewed") is not True:
            raise ValueError(f"Missing review: {path}")
        if record["sha256"] in hashes:
            raise ValueError(f"Duplicate approved image: {key}")
        hashes.add(record["sha256"])
        items.append((key, record))
    return items


def train(epochs):
    items = approved_records()
    counts = {split: sum(k.parts[0] == split for k, _ in items) for split in ("train", "val")}
    print("Reviewed photos:", counts, flush=True)
    if not all(any(k.parts[0] == split and r["boxes"] for k, r in items) for split in counts):
        print("Waiting for reviewed train and independent val sessions with labeled objects.")
        return
    if epochs < 1:
        raise ValueError("epochs must be positive")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as tmp:
        dataset = Path(tmp)
        for key, record in items:
            split = key.parts[0]
            name = record["sha256"]
            image = dataset / "images" / split / (name + ".jpg")
            label = dataset / "labels" / split / (name + ".txt")
            image.parent.mkdir(parents=True, exist_ok=True)
            label.parent.mkdir(parents=True, exist_ok=True)
            photo_image(key).save(image, quality=95)
            lines = []
            for box in record["boxes"]:
                x1, y1, x2, y2 = box["xyxy"]
                lines.append(f"{CLASSES.index(box['cls'])} {(x1+x2)/2:.8f} {(y1+y2)/2:.8f} {x2-x1:.8f} {y2-y1:.8f}")
            label.write_text("\n".join(lines), encoding="ascii")
        config = dataset / "data.yaml"
        config.write_text("path: " + json.dumps(dataset.as_posix()) +
                          "\ntrain: images/train\nval: images/val\nnames: " +
                          json.dumps(CLASSES) + "\n", encoding="utf8")
        detector = model(WEIGHTS)
        detector.train(data=str(config), epochs=epochs, imgsz=416, batch=4, workers=0,
                       project=str(ROOT / "runs"), name="field", pretrained=True, device="cpu",
                       fliplr=0, flipud=0, mosaic=0, seed=29, plots=False, amp=False)
        run = Path(detector.trainer.save_dir)
        write_json(run / "reviewed_sessions.json", {"splits": counts, "photos": [k.as_posix() for k, _ in items]})
        from ultralytics import YOLO
        comparison = {}
        for tag, weights in (("baseline", WEIGHTS), ("candidate", run / "weights/best.pt")):
            metrics = YOLO(str(weights)).val(data=str(config), imgsz=416, batch=4, workers=0,
                                            device="cpu", plots=False, project=str(run), name=tag)
            comparison[tag] = {"mAP50": float(metrics.box.map50), "mAP50_95": float(metrics.box.map)}
        write_json(run / "comparison.json", comparison)
        print(f"Candidate model: {run / 'weights/best.pt'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("draft").add_argument("--threshold", type=float, default=.15)
    commands.add_parser("train").add_argument("--epochs", type=int, default=100)
    args = parser.parse_args()
    if args.command == "draft":
        draft(args.threshold)
    else:
        train(args.epochs)
