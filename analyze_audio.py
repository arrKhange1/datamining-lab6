"""
Анализ аудио: громкость по времени + транскрипт Whisper.
Пустой транскрипт не игнорируем — пишем флаг empty=true.
"""

import json
from pathlib import Path

import numpy as np

from paths import AUDIO_DIR, META_DIR, TRANS_DIR, ensure_dirs

# tiny быстрее, base чуть точнее. Для коротких клипов tiny хватает.
WHISPER_MODEL = "base"
LANGUAGE = None  # авто; для русских роликов можно поставить "ru"


def rms_envelope(audio_path: Path, hop_sec: float = 0.5):
    """Средняя громкость (RMS) окнами — для поиска пиков на шкале."""
    import soundfile as sf

    wav, sr = sf.read(str(audio_path))
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    hop = max(1, int(sr * hop_sec))
    rows = []
    for i in range(0, len(wav), hop):
        chunk = wav[i : i + hop]
        if len(chunk) == 0:
            continue
        rms = float(np.sqrt(np.mean(chunk**2)))
        rows.append({"t": round(i / sr, 3), "rms": round(rms, 5)})
    return rows, sr


def transcribe(audio_path: Path, model_name=WHISPER_MODEL):
    import whisper

    model = whisper.load_model(model_name)
    kwargs = {"verbose": False}
    if LANGUAGE:
        kwargs["language"] = LANGUAGE
    result = model.transcribe(str(audio_path), **kwargs)
    segments = []
    for seg in result.get("segments") or []:
        segments.append(
            {
                "start": round(float(seg["start"]), 2),
                "end": round(float(seg["end"]), 2),
                "text": (seg.get("text") or "").strip(),
            }
        )
    text = (result.get("text") or "").strip()
    return {
        "language": result.get("language"),
        "text": text,
        "segments": segments,
        "empty": len(text) == 0,
        "model": model_name,
    }


def analyze_one(video_id: str, whisper_model=None):
    ensure_dirs()
    out_path = TRANS_DIR / f"{video_id}.json"
    if out_path.exists():
        print(f"  transcript {video_id}: cached")
        return json.loads(out_path.read_text(encoding="utf-8"))

    audio_path = AUDIO_DIR / f"{video_id}.wav"
    if not audio_path.exists():
        raise FileNotFoundError(f"no audio for {video_id}")

    envelope, sr = rms_envelope(audio_path)
    print(f"  whisper {video_id} ...")
    if whisper_model is None:
        tr = transcribe(audio_path)
    else:
        # модель уже загружена снаружи
        import whisper as _  # noqa

        result = whisper_model.transcribe(str(audio_path), verbose=False)
        segments = [
            {
                "start": round(float(s["start"]), 2),
                "end": round(float(s["end"]), 2),
                "text": (s.get("text") or "").strip(),
            }
            for s in (result.get("segments") or [])
        ]
        text = (result.get("text") or "").strip()
        tr = {
            "language": result.get("language"),
            "text": text,
            "segments": segments,
            "empty": len(text) == 0,
            "model": WHISPER_MODEL,
        }

    if tr["empty"]:
        print(f"  [warn] empty transcript: {video_id}")

    payload = {
        "video_id": video_id,
        "sample_rate": sr,
        "rms": envelope,
        "transcript": tr,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # коротко допишем в метаданные
    meta_path = META_DIR / f"{video_id}.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["transcript_empty"] = tr["empty"]
        meta["transcript_lang"] = tr.get("language")
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    return payload


def analyze_all():
    ensure_dirs()
    import whisper

    model = whisper.load_model(WHISPER_MODEL)
    for meta in sorted(META_DIR.glob("*.json")):
        analyze_one(meta.stem, whisper_model=model)


if __name__ == "__main__":
    analyze_all()
