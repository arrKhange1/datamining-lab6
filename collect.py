"""
Сбор видео и метаданных.
- прямые mp4 качаем urllib
- youtube / rutube — через yt-dlp
- технические поля — через ffprobe
Пропуск ролика всегда пишем в skipped.json с причиной.
"""

import json
import subprocess
import urllib.request
from pathlib import Path

from paths import AUDIO_DIR, META_DIR, SKIP_LOG, VIDEOS_DIR, ensure_dirs
from sources import VIDEOS


def load_skipped():
    if SKIP_LOG.exists():
        return json.loads(SKIP_LOG.read_text(encoding="utf-8"))
    return []


def save_skipped(rows):
    SKIP_LOG.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def mark_skip(video_id, reason, rows=None):
    rows = rows if rows is not None else load_skipped()
    rows = [r for r in rows if r.get("id") != video_id]
    rows.append({"id": video_id, "reason": reason})
    save_skipped(rows)
    print(f"[skip] {video_id}: {reason}")


def ffprobe_meta(path: Path) -> dict:
    """Технические метаданные файла через ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_streams",
        "-show_format",
        str(path),
    ]
    raw = subprocess.check_output(cmd)
    data = json.loads(raw)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    fmt = data.get("format", {})
    # fps может быть вида "30/1"
    fps_raw = v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1"
    try:
        num, den = fps_raw.split("/")
        fps = float(num) / float(den) if float(den) else 0.0
    except Exception:
        fps = 0.0
    duration = float(fmt.get("duration") or v.get("duration") or 0)
    return {
        "container": Path(fmt.get("format_name", "")).name if fmt else "",
        "format_name": fmt.get("format_name"),
        "codec_name": v.get("codec_name"),
        "width": int(v.get("width") or 0),
        "height": int(v.get("height") or 0),
        "fps": round(fps, 3),
        "duration": round(duration, 3),
        "bit_rate": int(fmt.get("bit_rate") or 0),
        "audio_codec": a.get("codec_name"),
        "size_bytes": int(fmt.get("size") or path.stat().st_size),
    }


def download_direct(url: str, out: Path, max_seconds: int = None):
    """Качаем файл. Если указан max_seconds — обрезаем ffmpeg-ом."""
    tmp = out.with_suffix(out.suffix + ".download")
    print(f"  download: {url}")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X) lab6-video-analysis/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as f:
        f.write(resp.read())
    if max_seconds:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(tmp),
            "-t",
            str(max_seconds),
            "-c",
            "copy",
            str(out),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        tmp.unlink(missing_ok=True)
    else:
        tmp.replace(out)


def download_ytdlp(url: str, out_tmpl: str, max_seconds: int = None) -> Path:
    import yt_dlp

    opts = {
        "outtmpl": out_tmpl,
        "format": "mp4/best[ext=mp4]/best",
        "quiet": True,
        "noplaylist": True,
    }
    if max_seconds:
        # скачиваем кусок с начала
        opts["download_ranges"] = lambda _info, _y: [{"start_time": 0, "end_time": max_seconds}]
        opts["force_keyframes_at_cuts"] = True

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info))
        if not path.exists():
            # иногда расширение другое
            cand = list(Path(out_tmpl).parent.glob(f"{info.get('id')}.*"))
            if cand:
                path = cand[0]
        return path, info


def collect_one(item: dict, skipped: list) -> dict:
    ensure_dirs()
    vid = item["id"]
    out_video = VIDEOS_DIR / f"{vid}.mp4"
    meta_path = META_DIR / f"{vid}.json"

    platform_meta = {
        "id": vid,
        "url": item.get("url"),
        "note": item.get("note", ""),
        "title": item.get("note", vid),
        "description": item.get("note", ""),
        "tags": [],
        "category": None,
        "views": None,
        "likes": None,
    }

    try:
        # уже лежит локальный файл
        if item.get("local_path"):
            src = Path(item["local_path"])
            if not src.is_absolute():
                src = Path(__file__).resolve().parent / src
            if not src.exists():
                mark_skip(vid, f"local file missing: {src}", skipped)
                return None
            if src.resolve() != out_video.resolve():
                out_video.write_bytes(src.read_bytes())
        elif item.get("direct"):
            if not out_video.exists():
                raw_ext = item.get("ext") or "mp4"
                raw = VIDEOS_DIR / f"{vid}.source.{raw_ext}"
                download_direct(item["url"], raw, None)
                max_s = item.get("max_seconds")
                # всегда пишем во временный mp4, потом переименовываем
                tmp_mp4 = VIDEOS_DIR / f"{vid}.tmp.mp4"
                cmd = ["ffmpeg", "-y", "-i", str(raw)]
                if max_s:
                    cmd += ["-t", str(max_s)]
                cmd += [
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-ac",
                    "1",
                    str(tmp_mp4),
                ]
                subprocess.run(cmd, check=True, capture_output=True)
                tmp_mp4.replace(out_video)
                raw.unlink(missing_ok=True)
        else:
            if not out_video.exists():
                path, info = download_ytdlp(
                    item["url"],
                    str(VIDEOS_DIR / f"{vid}.%(ext)s"),
                    item.get("max_seconds"),
                )
                if path.suffix.lower() != ".mp4":
                    subprocess.run(
                        ["ffmpeg", "-y", "-i", str(path), "-c:v", "libx264", "-c:a", "aac", str(out_video)],
                        check=True,
                        capture_output=True,
                    )
                    path.unlink(missing_ok=True)
                elif path != out_video:
                    path.rename(out_video)
                platform_meta.update(
                    {
                        "title": info.get("title") or platform_meta["title"],
                        "description": (info.get("description") or "")[:2000],
                        "views": info.get("view_count"),
                        "likes": info.get("like_count"),
                        "upload_date": info.get("upload_date"),
                        "duration_meta": info.get("duration"),
                        "tags": info.get("tags") or [],
                        "category": info.get("categories", [None])[0]
                        if info.get("categories")
                        else None,
                    }
                )
    except Exception as e:
        mark_skip(vid, f"download failed: {e}", skipped)
        return None

    if not out_video.exists() or out_video.stat().st_size < 1000:
        mark_skip(vid, "file missing or too small", skipped)
        return None

    try:
        tech = ffprobe_meta(out_video)
    except Exception as e:
        mark_skip(vid, f"ffprobe failed: {e}", skipped)
        return None

    if tech["duration"] <= 0:
        mark_skip(vid, "zero duration", skipped)
        return None

    full = {**platform_meta, "tech": tech, "video_path": str(out_video)}
    meta_path.write_text(json.dumps(full, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[ok] {vid}: {tech['width']}x{tech['height']} {tech['fps']}fps {tech['duration']}s")
    return full


def collect_all():
    ensure_dirs()
    skipped = load_skipped()
    results = []
    for item in VIDEOS:
        meta = collect_one(item, skipped)
        if meta:
            results.append(meta)
    print(f"collected: {len(results)}, skipped: {len(load_skipped())}")
    return results


if __name__ == "__main__":
    collect_all()
