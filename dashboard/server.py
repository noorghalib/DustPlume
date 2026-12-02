"""Start with python dashboard/server.py. Requires the prototype's NumPy and Pillow."""
import argparse
import hashlib
import json
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "prototype"))
manifest = ROOT / "imagery_manifest.jsonl"
rows = [json.loads(line) for line in manifest.read_text().splitlines()] if manifest.exists() else []
scenes = {r["date"]: r for r in rows if r["quality"] == "candidate" and r.get("file") and (ROOT / r["file"]).is_file()}
live_index = ROOT / "live_index.json"
live = json.loads(live_index.read_text()) if live_index.exists() else {}
scenes.update(live)
lock = threading.Lock()


def mask_bytes(row):
    from cnn_runtime import MODEL, predict
    with lock:
        key = hashlib.sha256()
        for p in (MODEL, ROOT/"prototype/cnn_runtime.py", ROOT/"prototype/cloud_aware.py", ROOT/"prototype/dust_model.py"):
            key.update(p.read_bytes())
        cache = HERE / "cache" / key.hexdigest()[:20]
        cache.mkdir(parents=True, exist_ok=True)
        file = cache / (row["pixel_sha256"] + ".bin")
        if file.exists() and file.stat().st_size == 840*660:
            return file.read_bytes()
        mask = predict(ROOT / row["file"])
        if mask.shape != (660, 840):
            raise ValueError("Unexpected mask size")
        data = mask.tobytes()
        temp = file.with_suffix(".part")
        temp.write_bytes(data)
        temp.replace(file)
        return data


def update_monitor(day):
    """Publish only after the downloaded image and CNN mask are both available."""
    from collect_training_years import IMAGES, collect
    global scenes
    IMAGES.mkdir(exist_ok=True)
    for offset in range(3):
        date = (day - timedelta(days=offset)).isoformat()
        if date in live:
            return date
        for satellite in ("Aqua", "Terra"):
            row = collect(date, satellite, attempts=1, refresh=True)
            if row["quality"] != "candidate":
                print(date, satellite, row.get("error", row["quality"]), flush=True)
                continue
            mask_bytes(row)
            updated = {**live, date: row}
            temp = live_index.with_suffix(".part")
            temp.write_text(json.dumps(updated))
            temp.replace(live_index)
            live.update(updated)
            scenes = {**scenes, date: row}
            print("Published", date, satellite, flush=True)
            return date
    return None


def monitor():
    while True:
        try:
            yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)
            update_monitor(yesterday)
        except Exception as exc:
            print("Update failed:", exc, flush=True)
        time.sleep(3600)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        static = {"/": ("index.html","text/html; charset=utf-8"), "/app.js": ("app.js","text/javascript"),
                  "/style.css": ("style.css","text/css")}
        try:
            if url.path in static:
                name, mime = static[url.path]
                data = (HERE / name).read_bytes()
            elif url.path == "/archive":
                mime = "application/json"
                data = json.dumps({day:dict(satellite=r["satellite"], live=day in live, id=Path(r["file"]).stem,
                                            bounds=list(map(float,parse_qs(urlsplit(r["source"]).query)["BBOX"][0].split(","))))
                                   for day,r in scenes.items()}).encode()
            elif url.path in ("/image","/mask"):
                row = scenes[parse_qs(url.query).get("date", [""])[0]]
                if url.path == "/image":
                    data, mime = (ROOT / row["file"]).read_bytes(), "image/png"
                else:
                    data, mime = mask_bytes(row), "application/octet-stream"
            else:
                return self.send_error(404)
            self.send_response(200)
            if url.path == "/mask":
                self.send_header("X-DustPlume-Model", "CNN")
                self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (KeyError, FileNotFoundError):
            self.send_error(404)
        except Exception as exc:
            self.log_error("%s", exc)
            self.send_error(503)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--monitor", action="store_true")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    if args.monitor:
        threading.Thread(target=monitor, daemon=True).start()
    print(f"DustPlume: http://{args.host}:{args.port}", flush=True)
    server.serve_forever()
