"""
Веб-интерфейс на FastAPI: поиск, список роликов с темами,
временная шкала событий и переход к кадру.
Запуск: uvicorn app:app --reload  или  python app.py
"""

import json
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from paths import DET_DIR, EVENTS_DIR, FRAMES_DIR, META_DIR, TOPICS_DIR, TRANS_DIR, VIDEOS_DIR

app = FastAPI(title="Video analysis lab6")


def load_index():
    topics = {}
    topics_path = TOPICS_DIR / "topics.json"
    if topics_path.exists():
        tdata = json.loads(topics_path.read_text(encoding="utf-8"))
        for d in tdata.get("docs") or []:
            topics[d["id"]] = d
        nmf = (tdata.get("methods") or {}).get("nmf") or {}
        for row in nmf.get("doc_topics") or []:
            topics.setdefault(row["id"], {})["nmf_topic"] = row["main"]

    videos = []
    for meta_path in sorted(META_DIR.glob("*.json")):
        vid = meta_path.stem
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        tr = json.loads((TRANS_DIR / f"{vid}.json").read_text(encoding="utf-8")) if (TRANS_DIR / f"{vid}.json").exists() else {}
        det = json.loads((DET_DIR / f"{vid}.json").read_text(encoding="utf-8")) if (DET_DIR / f"{vid}.json").exists() else {}
        ev = json.loads((EVENTS_DIR / f"{vid}.json").read_text(encoding="utf-8")) if (EVENTS_DIR / f"{vid}.json").exists() else {}
        videos.append(
            {
                "id": vid,
                "title": meta.get("title") or vid,
                "note": meta.get("note") or "",
                "duration": meta.get("tech", {}).get("duration") or 0,
                "sample_fps": meta.get("sample_fps"),
                "objects": det.get("class_counts") or {},
                "segments": (tr.get("transcript") or {}).get("segments") or [],
                "transcript_empty": (tr.get("transcript") or {}).get("empty"),
                "events": ev.get("events") or [],
                "topic": topics.get(vid) or {},
                "has_video": (VIDEOS_DIR / f"{vid}.mp4").exists(),
            }
        )
    return videos


INDEX_HTML = """<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8"/>
  <title>Анализ видео — лаб. 6</title>
  <style>
    body { font-family: system-ui, sans-serif; margin: 24px; max-width: 1100px; }
    h1 { margin-bottom: 4px; }
    .muted { color: #666; margin-bottom: 18px; }
    input[type=text] { width: 60%; padding: 8px; }
    button { padding: 8px 14px; margin-left: 6px; }
    .row { display: flex; gap: 18px; margin-top: 18px; }
    .col { flex: 1; }
    select { width: 100%; padding: 8px; }
    video { width: 100%; background: #111; max-height: 360px; }
    #frame { max-width: 100%; border: 1px solid #ddd; }
    pre { background: #f6f6f6; padding: 10px; overflow: auto; max-height: 280px; }
    .hit { padding: 4px 0; border-bottom: 1px solid #eee; cursor: pointer; }
    .hit:hover { background: #f0f7ff; }
    table { border-collapse: collapse; width: 100%; font-size: 14px; }
    td, th { border-bottom: 1px solid #eee; padding: 4px 6px; text-align: left; }
  </style>
</head>
<body>
  <h1>Анализ видеоданных</h1>
  <div class="muted">Поиск по речи и объектам · темы роликов · переход к моменту на шкале</div>

  <div>
    <input id="q" type="text" placeholder="person / car / pasta / rocket ..."/>
    <button type="button" onclick="doSearch()">Найти</button>
  </div>
  <div id="hits"></div>

  <div class="row">
    <div class="col">
      <label>Ролик</label>
      <select id="vid" onchange="loadVideo()"></select>
      <div id="info" style="margin-top:10px"></div>
      <video id="player" controls></video>
      <div style="margin-top:8px">
        Перейти к секунде:
        <input id="t" type="number" step="0.5" value="0" style="width:80px"/>
        <button type="button" onclick="jump()">Показать кадр</button>
      </div>
      <img id="frame" alt="кадр"/>
    </div>
    <div class="col">
      <h3>Временная шкала событий</h3>
      <div id="events"></div>
    </div>
  </div>

<script>
let videos = [];

async function init() {
  const r = await fetch('/api/videos');
  videos = await r.json();
  const sel = document.getElementById('vid');
  sel.innerHTML = videos.map(v => `<option value="${v.id}">${v.id} — ${v.title}</option>`).join('');
  loadVideo();
}

function current() {
  const id = document.getElementById('vid').value;
  return videos.find(v => v.id === id);
}

function loadVideo() {
  const v = current();
  if (!v) return;
  const topic = v.topic || {};
  const objs = Object.entries(v.objects).slice(0,8).map(([k,c]) => `${k}(${c})`).join(', ') || '—';
  document.getElementById('info').innerHTML =
    `<b>${v.id}</b><br>${v.note}<br>
     Длина: ${v.duration.toFixed(1)}с · sample_fps=${v.sample_fps}<br>
     Тема: кластер=${topic.cluster}, nmf=${topic.nmf_topic}<br>
     Объекты: ${objs}<br>
     Пустой транскрипт: ${v.transcript_empty}<br>
     Событий: ${v.events.length}`;
  document.getElementById('player').src = v.has_video ? `/video/${v.id}` : '';
  const rows = v.events.slice(0,100).map(e =>
    `<tr onclick="setT(${e.t})"><td>${e.t.toFixed(1)}</td><td>${e.type}</td><td>${e.label}</td></tr>`
  ).join('');
  document.getElementById('events').innerHTML =
    `<table><tr><th>t</th><th>тип</th><th>метка</th></tr>${rows}</table>`;
  jump();
}

function setT(t) {
  document.getElementById('t').value = t;
  const p = document.getElementById('player');
  p.currentTime = t;
  jump();
}

async function jump() {
  const v = current();
  const t = document.getElementById('t').value || 0;
  document.getElementById('frame').src = `/api/frame/${v.id}?t=${t}&_=${Date.now()}`;
  const p = document.getElementById('player');
  if (p.src) p.currentTime = Number(t);
}

async function doSearch() {
  const q = document.getElementById('q').value;
  const r = await fetch('/api/search?q=' + encodeURIComponent(q));
  const hits = await r.json();
  const box = document.getElementById('hits');
  if (!hits.length) { box.innerHTML = '<p>Ничего не найдено.</p>'; return; }
  box.innerHTML = hits.slice(0,60).map(h =>
    `<div class="hit" onclick="selectHit('${h.video}', ${h.start})">
      <b>[${h.video}]</b> t=${h.start.toFixed(1)}s — ${h.text}
     </div>`
  ).join('');
}

function selectHit(id, t) {
  document.getElementById('vid').value = id;
  loadVideo();
  document.getElementById('t').value = t;
  jump();
}

init().then(() => {
  const params = new URLSearchParams(location.search);
  const q = params.get('q');
  if (q) {
    document.getElementById('q').value = q;
    doSearch();
  }
  const vid = params.get('vid');
  if (vid) {
    document.getElementById('vid').value = vid;
    loadVideo();
  }
});
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def home():
    return INDEX_HTML


@app.get("/api/videos")
def api_videos():
    return load_index()


@app.get("/api/search")
def api_search(q: str = Query("")):
    q = (q or "").strip().lower()
    if not q:
        return []
    hits = []
    for v in load_index():
        for seg in v["segments"]:
            if q in (seg.get("text") or "").lower():
                hits.append({"video": v["id"], "start": seg["start"], "text": seg["text"], "kind": "speech"})
        for cls, cnt in v["objects"].items():
            if q in cls.lower():
                t0 = 0.0
                det_path = DET_DIR / f"{v['id']}.json"
                if det_path.exists():
                    det = json.loads(det_path.read_text(encoding="utf-8"))
                    for fr in det.get("frames") or []:
                        if any(o["cls"] == cls for o in fr["objects"]):
                            t0 = fr["t"]
                            break
                hits.append({"video": v["id"], "start": t0, "text": f"объект {cls} ×{cnt}", "kind": "object"})
        for e in v["events"]:
            if q in (e.get("label") or "").lower() or q in (e.get("type") or "").lower():
                hits.append({"video": v["id"], "start": e["t"], "text": e["label"], "kind": "event"})
    return hits


@app.get("/api/frame/{video_id}")
def api_frame(video_id: str, t: float = 0.0):
    index_path = FRAMES_DIR / video_id / "index.json"
    if not index_path.exists():
        return JSONResponse({"error": "no frames"}, status_code=404)
    index = json.loads(index_path.read_text(encoding="utf-8"))
    frames = index.get("frames") or []
    if not frames:
        return JSONResponse({"error": "empty"}, status_code=404)
    best = min(frames, key=lambda f: abs(f["t"] - t))
    path = FRAMES_DIR / video_id / best["file"]
    if not path.exists():
        return JSONResponse({"error": "missing file"}, status_code=404)
    return FileResponse(path, media_type="image/jpeg")


@app.get("/video/{video_id}")
def api_video(video_id: str):
    path = VIDEOS_DIR / f"{video_id}.mp4"
    if not path.exists():
        return JSONResponse({"error": "no video"}, status_code=404)
    return FileResponse(path, media_type="video/mp4")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=7860, reload=False)
