"""
Локальные короткие ролики с озвучкой (macOS say / ffmpeg).
Нужны, когда YouTube недоступен из‑за бот-проверки,
а для Whisper и тематики нужна живая речь.
"""

import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from paths import VIDEOS_DIR, ensure_dirs

CLIPS = [
    {
        "id": "local_cooking",
        "text": (
            "Today we cook pasta. Boil water in a pot. Add salt. "
            "Put spaghetti into the boiling water. Stir the pasta. "
            "Prepare tomato sauce with garlic and olive oil. "
            "Mix pasta with sauce and serve hot."
        ),
        "color": (40, 90, 200),
        "label": "COOKING",
    },
    {
        "id": "local_cars",
        "text": (
            "Look at the city traffic. Cars and trucks move on the road. "
            "A red car stops at the traffic light. Buses wait for passengers. "
            "Drivers should follow road signs and keep a safe distance."
        ),
        "color": (60, 60, 60),
        "label": "CARS",
    },
    {
        "id": "local_space",
        "text": (
            "The rocket stands on the launch pad. Engines start with a loud roar. "
            "Smoke and fire appear under the rocket. "
            "The spacecraft leaves the Earth and flies into space. "
            "Astronauts check the orbit and solar panels."
        ),
        "color": (20, 20, 80),
        "label": "SPACE",
    },
    {
        "id": "local_animals",
        "text": (
            "In the forest we see a rabbit and a bird. "
            "The dog runs across the grass. A cat sits on a stone. "
            "Animals look for food and water near the river."
        ),
        "color": (40, 120, 40),
        "label": "ANIMALS",
    },
    {
        "id": "local_sports",
        "text": (
            "The football match starts on the green field. "
            "Players pass the ball and run fast. "
            "The goalkeeper catches the ball. Fans cheer in the stadium."
        ),
        "color": (30, 140, 30),
        "label": "SPORTS",
    },
]


def synth_voice(text: str, wav_path: Path):
    """Сначала пробуем say (macOS), иначе ffmpeg sine+тишина как заглушка."""
    aiff = wav_path.with_suffix(".aiff")
    try:
        subprocess.run(
            ["say", "-o", str(aiff), text],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(aiff), "-ac", "1", "-ar", "16000", str(wav_path)],
            check=True,
            capture_output=True,
        )
        aiff.unlink(missing_ok=True)
        return
    except Exception:
        pass
    # запасной вариант: тишина нужной длины ~ длине текста
    sec = max(8, min(25, len(text.split()) * 0.45))
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:duration={sec}",
            "-ac",
            "1",
            "-ar",
            "16000",
            str(wav_path),
        ],
        check=True,
        capture_output=True,
    )


def make_clip(item: dict, out: Path):
    ensure_dirs()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        wav = td / "voice.wav"
        synth_voice(item["text"], wav)

        # длина по аудио
        import soundfile as sf

        audio, sr = sf.read(str(wav))
        duration = len(audio) / sr
        fps = 10
        n = int(duration * fps)
        w, h = 640, 360
        frames_dir = td / "frames"
        frames_dir.mkdir()

        for i in range(n):
            t = i / fps
            img = np.zeros((h, w, 3), dtype=np.uint8)
            img[:] = item["color"]
            # двигающийся «объект» — прямоугольник / круг
            x = int((t * 80) % (w - 80))
            y = 120 + int(40 * np.sin(t))
            if item["id"] == "local_cars":
                cv2.rectangle(img, (x, y), (x + 90, y + 40), (0, 0, 220), -1)
                cv2.circle(img, (x + 20, y + 40), 10, (20, 20, 20), -1)
                cv2.circle(img, (x + 70, y + 40), 10, (20, 20, 20), -1)
            elif item["id"] == "local_space":
                pts = np.array([[w // 2, h - 40 - i], [w // 2 - 25, h - i], [w // 2 + 25, h - i]])
                cv2.fillPoly(img, [pts], (200, 200, 200))
                cv2.circle(img, (80, 60), 20, (0, 255, 255), -1)
            elif item["id"] == "local_animals":
                cv2.ellipse(img, (x + 40, y + 30), (40, 25), 0, 0, 360, (200, 200, 200), -1)
                cv2.circle(img, (x + 70, y + 10), 18, (200, 200, 200), -1)
            elif item["id"] == "local_sports":
                cv2.rectangle(img, (80, 80), (560, 300), (40, 160, 40), -1)
                cv2.circle(img, (x + 40, y + 20), 18, (255, 255, 255), -1)
            else:
                cv2.circle(img, (x + 40, y + 20), 35, (0, 200, 255), -1)
                cv2.rectangle(img, (50, 250), (200, 320), (30, 30, 30), -1)

            cv2.putText(
                img,
                item["label"],
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.0,
                (255, 255, 255),
                2,
            )
            cv2.imwrite(str(frames_dir / f"f_{i:04d}.jpg"), img)

        # склеиваем кадры + звук
        list_file = td / "list.txt"
        # ffmpeg pattern
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(frames_dir / "f_%04d.jpg"),
                "-i",
                str(wav),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-shortest",
                str(out),
            ],
            check=True,
            capture_output=True,
        )
        print(f"[ok] local clip {out.name} ({duration:.1f}s)")


def main():
    ensure_dirs()
    for item in CLIPS:
        out = VIDEOS_DIR / f"{item['id']}.mp4"
        if out.exists():
            print(f"cached {out.name}")
            continue
        make_clip(item, out)


if __name__ == "__main__":
    main()
