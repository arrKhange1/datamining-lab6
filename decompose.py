"""
Декомпозиция ролика: кадры + аудио.
Частоту кадров подбираем под длину ролика
(типичная ошибка — одна и та же частота для всех).
"""

import json
import subprocess
from pathlib import Path

import cv2

from paths import AUDIO_DIR, FRAMES_DIR, META_DIR, ensure_dirs


def choose_sample_fps(duration: float, native_fps: float) -> float:
    """
    Короткие ролики — чаще, длинные — реже.
    Так не теряем события на коротком клипе и не жжём часы на длинном.
    """
    if duration <= 30:
        target = 2.0
    elif duration <= 90:
        target = 1.0
    elif duration <= 300:
        target = 0.5
    else:
        target = 0.25
    # не чаще исходного fps
    if native_fps > 0:
        target = min(target, native_fps)
    return target


def extract_audio(video_path: Path, audio_path: Path):
    """Моно 16kHz — удобно для Whisper."""
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        str(audio_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def extract_frames(video_path: Path, frames_dir: Path, sample_fps: float):
    """Сохраняем кадры раз в 1/sample_fps секунд + индекс JSON."""
    frames_dir.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {video_path}")

    native_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, int(round(native_fps / sample_fps)))
    index = []
    idx = 0
    saved = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % step == 0:
            t = idx / native_fps
            name = f"frame_{saved:05d}_t{t:.2f}.jpg"
            out = frames_dir / name
            cv2.imwrite(str(out), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            index.append({"i": saved, "frame_idx": idx, "t": round(t, 3), "file": name})
            saved += 1
        idx += 1

    cap.release()
    (frames_dir / "index.json").write_text(
        json.dumps(
            {
                "video": str(video_path),
                "native_fps": native_fps,
                "sample_fps": sample_fps,
                "step": step,
                "n_frames": saved,
                "frames": index,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return index


def decompose_one(video_id: str):
    ensure_dirs()
    meta_path = META_DIR / f"{video_id}.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"no metadata for {video_id}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    video_path = Path(meta["video_path"])
    tech = meta["tech"]

    sample_fps = choose_sample_fps(tech["duration"], tech["fps"])
    frames_dir = FRAMES_DIR / video_id
    audio_path = AUDIO_DIR / f"{video_id}.wav"

    # не пересчитываем, если уже есть
    index_path = frames_dir / "index.json"
    if not index_path.exists():
        print(f"  frames {video_id}: sample_fps={sample_fps}")
        extract_frames(video_path, frames_dir, sample_fps)
    else:
        print(f"  frames {video_id}: cached")

    if not audio_path.exists():
        print(f"  audio {video_id}")
        extract_audio(video_path, audio_path)
    else:
        print(f"  audio {video_id}: cached")

    # допишем в метаданные выбранную частоту
    meta["sample_fps"] = sample_fps
    meta["audio_path"] = str(audio_path)
    meta["frames_dir"] = str(frames_dir)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def decompose_all():
    ensure_dirs()
    ids = [p.stem for p in META_DIR.glob("*.json")]
    for vid in sorted(ids):
        try:
            decompose_one(vid)
        except Exception as e:
            print(f"[fail] decompose {vid}: {e}")


if __name__ == "__main__":
    decompose_all()
