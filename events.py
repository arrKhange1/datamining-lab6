"""
События по времени: пики громкости, всплески числа объектов,
появление редких классов, смена «сцены» по набору объектов.
"""

import json
from collections import Counter

import numpy as np

from paths import DET_DIR, EVENTS_DIR, META_DIR, TRANS_DIR, ensure_dirs

# пороги после ручной проверки на 2–3 роликах
RMS_Z = 1.5          # громкость выше среднего + 1.5σ
OBJ_Z = 1.3          # число объектов выше обычного
MIN_GAP_SEC = 2.0    # не плодим события каждые 0.1с


def _peaks(values, times, z_thresh, min_gap):
    arr = np.array(values, dtype=float)
    if len(arr) < 3:
        return []
    mu, sigma = float(arr.mean()), float(arr.std() + 1e-6)
    hits = []
    last_t = -1e9
    for t, v in zip(times, arr):
        z = (v - mu) / sigma
        if z >= z_thresh and (t - last_t) >= min_gap:
            hits.append({"t": float(t), "value": float(v), "z": round(float(z), 2)})
            last_t = t
    return hits


def build_events(video_id: str):
    ensure_dirs()
    out_path = EVENTS_DIR / f"{video_id}.json"

    det = json.loads((DET_DIR / f"{video_id}.json").read_text(encoding="utf-8"))
    tr = json.loads((TRANS_DIR / f"{video_id}.json").read_text(encoding="utf-8"))
    meta = json.loads((META_DIR / f"{video_id}.json").read_text(encoding="utf-8"))

    events = []

    # 1) пики громкости
    rms_rows = tr.get("rms") or []
    for p in _peaks(
        [r["rms"] for r in rms_rows],
        [r["t"] for r in rms_rows],
        RMS_Z,
        MIN_GAP_SEC,
    ):
        events.append(
            {
                "t": p["t"],
                "type": "loud",
                "label": f"громкий момент (z={p['z']})",
                "score": p["z"],
            }
        )

    # 2) всплески числа объектов
    frames = det.get("frames") or []
    for p in _peaks(
        [f["n"] for f in frames],
        [f["t"] for f in frames],
        OBJ_Z,
        MIN_GAP_SEC,
    ):
        events.append(
            {
                "t": p["t"],
                "type": "objects_peak",
                "label": f"много объектов ({int(p['value'])})",
                "score": p["z"],
            }
        )

    # 3) первое появление «интересных» классов
    interesting = {"person", "car", "truck", "bus", "dog", "cat", "bird", "horse", "airplane", "boat"}
    seen = set()
    for f in frames:
        classes = {o["cls"] for o in f["objects"]}
        new = classes & interesting - seen
        for c in sorted(new):
            events.append(
                {
                    "t": f["t"],
                    "type": "first_object",
                    "label": f"появился объект: {c}",
                    "score": 1.0,
                    "cls": c,
                }
            )
            seen.add(c)

    # 4) смена набора объектов (грубая «смена сцены»)
    prev = None
    last_change = -1e9
    for f in frames:
        sig = tuple(sorted({o["cls"] for o in f["objects"]}))
        if prev is not None and sig != prev and (f["t"] - last_change) >= MIN_GAP_SEC:
            # игнорируем пустые ↔ почти пустые
            if sig or prev:
                events.append(
                    {
                        "t": f["t"],
                        "type": "scene_change",
                        "label": f"смена набора объектов: {', '.join(sig) or 'пусто'}",
                        "score": 0.8,
                    }
                )
                last_change = f["t"]
        prev = sig

    # 5) сегменты речи как события (удобно кликать в UI)
    for seg in tr.get("transcript", {}).get("segments") or []:
        if seg.get("text"):
            events.append(
                {
                    "t": seg["start"],
                    "type": "speech",
                    "label": seg["text"][:80],
                    "score": 0.5,
                    "end": seg["end"],
                }
            )

    events.sort(key=lambda e: e["t"])

    # статистика сущностей
    class_counts = det.get("class_counts") or {}
    stats = {
        "n_events": len(events),
        "by_type": dict(Counter(e["type"] for e in events)),
        "top_objects": class_counts,
        "transcript_empty": tr.get("transcript", {}).get("empty", False),
        "duration": meta.get("tech", {}).get("duration"),
    }

    payload = {
        "video_id": video_id,
        "thresholds": {"rms_z": RMS_Z, "obj_z": OBJ_Z, "min_gap": MIN_GAP_SEC},
        "stats": stats,
        "events": events,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  events {video_id}: {len(events)}")
    return payload


def build_all():
    ensure_dirs()
    for p in sorted(DET_DIR.glob("*.json")):
        vid = p.stem
        if not (TRANS_DIR / f"{vid}.json").exists():
            print(f"[skip] events {vid}: no transcript yet")
            continue
        build_events(vid)


if __name__ == "__main__":
    build_all()
