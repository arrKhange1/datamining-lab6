"""
Полный пайплайн: сбор → декомпозиция → YOLO → Whisper → события → темы.
Промежуточные файлы не пересчитываем заново.
"""

import argparse
import json

from analyze_audio import analyze_all
from analyze_video import detect_all
from collect import collect_all
from decompose import decompose_all
from events import build_all
from paths import DET_DIR, EVENTS_DIR, META_DIR, OUTPUT_DIR, TOPICS_DIR, TRANS_DIR, ensure_dirs
from topics import fit_topics


def summary():
    ensure_dirs()
    videos = []
    for meta_path in sorted(META_DIR.glob("*.json")):
        vid = meta_path.stem
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        det = DET_DIR / f"{vid}.json"
        tr = TRANS_DIR / f"{vid}.json"
        ev = EVENTS_DIR / f"{vid}.json"
        row = {
            "id": vid,
            "title": meta.get("title"),
            "note": meta.get("note"),
            "duration": meta.get("tech", {}).get("duration"),
            "sample_fps": meta.get("sample_fps"),
            "has_detections": det.exists(),
            "has_transcript": tr.exists(),
            "has_events": ev.exists(),
        }
        if det.exists():
            d = json.loads(det.read_text(encoding="utf-8"))
            row["top_objects"] = list((d.get("class_counts") or {}).items())[:5]
        if tr.exists():
            t = json.loads(tr.read_text(encoding="utf-8"))
            row["transcript_empty"] = t.get("transcript", {}).get("empty")
            row["transcript_preview"] = (t.get("transcript", {}).get("text") or "")[:120]
        if ev.exists():
            e = json.loads(ev.read_text(encoding="utf-8"))
            row["n_events"] = e.get("stats", {}).get("n_events")
        videos.append(row)

    topics = None
    if (TOPICS_DIR / "topics.json").exists():
        topics = json.loads((TOPICS_DIR / "topics.json").read_text(encoding="utf-8"))

    payload = {"n_videos": len(videos), "videos": videos, "topics": topics}
    (OUTPUT_DIR / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"n_videos": len(videos)}, ensure_ascii=False))
    return payload


def run_all(n_topics=3):
    print("=== 1. collect ===")
    collect_all()
    print("=== 2. decompose ===")
    decompose_all()
    print("=== 3. yolo ===")
    detect_all()
    print("=== 4. whisper ===")
    analyze_all()
    print("=== 5. events ===")
    build_all()
    print("=== 6. topics ===")
    fit_topics(n_topics=n_topics, method="both")
    print("=== 7. summary ===")
    summary()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Video analysis pipeline")
    parser.add_argument("--step", default="all", help="all|collect|decompose|detect|audio|events|topics|summary")
    parser.add_argument("--topics", type=int, default=3)
    args = parser.parse_args()

    if args.step == "all":
        run_all(n_topics=args.topics)
    elif args.step == "collect":
        collect_all()
    elif args.step == "decompose":
        decompose_all()
    elif args.step == "detect":
        detect_all()
    elif args.step == "audio":
        analyze_all()
    elif args.step == "events":
        build_all()
    elif args.step == "topics":
        fit_topics(n_topics=args.topics, method="both")
    elif args.step == "summary":
        summary()
    else:
        raise SystemExit(f"unknown step: {args.step}")
