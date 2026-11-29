"""Папки проекта. Все промежуточные результаты кладём в файлы."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
VIDEOS_DIR = DATA / "videos"
AUDIO_DIR = DATA / "audio"
FRAMES_DIR = DATA / "frames"
META_DIR = DATA / "metadata"
DET_DIR = DATA / "detections"
TRANS_DIR = DATA / "transcripts"
EVENTS_DIR = DATA / "events"
TOPICS_DIR = DATA / "topics"
OUTPUT_DIR = ROOT / "output"
SKIP_LOG = DATA / "skipped.json"


def ensure_dirs():
    for p in [
        VIDEOS_DIR,
        AUDIO_DIR,
        FRAMES_DIR,
        META_DIR,
        DET_DIR,
        TRANS_DIR,
        EVENTS_DIR,
        TOPICS_DIR,
        OUTPUT_DIR,
    ]:
        p.mkdir(parents=True, exist_ok=True)
