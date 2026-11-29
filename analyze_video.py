"""
Детекция объектов на кадрах (YOLOv8n).
Порог conf подобран вручную на выборке кадров (см. README).
Результаты пишем в data/detections/ — повторный прогон не нужен.
"""

import json
from collections import Counter
from pathlib import Path

from paths import DET_DIR, FRAMES_DIR, META_DIR, ensure_dirs

# порог после ручной проверки: ниже 0.35 много мусора, выше 0.55 теряем мелкие объекты
CONF_THRESHOLD = 0.4
IOU_THRESHOLD = 0.5
MODEL_NAME = "yolov8n.pt"


def load_model():
    from ultralytics import YOLO

    return YOLO(MODEL_NAME)


def detect_frames(video_id: str, model=None, conf=CONF_THRESHOLD):
    ensure_dirs()
    out_path = DET_DIR / f"{video_id}.json"
    if out_path.exists():
        print(f"  detections {video_id}: cached")
        return json.loads(out_path.read_text(encoding="utf-8"))

    frames_dir = FRAMES_DIR / video_id
    index_path = frames_dir / "index.json"
    if not index_path.exists():
        raise FileNotFoundError(f"no frames for {video_id}")

    index = json.loads(index_path.read_text(encoding="utf-8"))
    if model is None:
        model = load_model()

    rows = []
    class_counter = Counter()

    for fr in index["frames"]:
        img = frames_dir / fr["file"]
        results = model.predict(
            str(img),
            conf=conf,
            iou=IOU_THRESHOLD,
            verbose=False,
        )
        boxes = []
        for box in results[0].boxes:
            cls_id = int(box.cls)
            name = model.names[cls_id]
            score = float(box.conf)
            xyxy = [round(float(x), 2) for x in box.xyxy[0].tolist()]
            boxes.append({"cls": name, "conf": round(score, 3), "xyxy": xyxy})
            class_counter[name] += 1
        rows.append({"t": fr["t"], "file": fr["file"], "objects": boxes, "n": len(boxes)})

    payload = {
        "video_id": video_id,
        "model": MODEL_NAME,
        "conf": conf,
        "iou": IOU_THRESHOLD,
        "n_frames": len(rows),
        "class_counts": dict(class_counter.most_common()),
        "frames": rows,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  detections {video_id}: {len(rows)} frames, top={class_counter.most_common(5)}")
    return payload


def detect_all():
    ensure_dirs()
    model = load_model()
    for meta in sorted(META_DIR.glob("*.json")):
        detect_frames(meta.stem, model=model)


if __name__ == "__main__":
    detect_all()
