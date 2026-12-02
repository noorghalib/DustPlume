"""Collect and audit Iraq Aqua true-color imagery for 2022 and 2023."""
import hashlib
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import urlopen

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent
IMAGES = ROOT / "satellite_images"
ENDPOINT = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?"


def inspect_png(data):
    with Image.open(io.BytesIO(data)) as image:
        if image.format != "PNG" or image.size != (840, 660):
            raise ValueError("Unexpected image format or size")
        image.load()
        rgba = image.convert("RGBA")
        r, g, b, alpha = rgba.split()
        visible = ImageChops.multiply(ImageChops.lighter(ImageChops.lighter(r, g), b), alpha)
        fraction = 1 - visible.histogram()[0] / (840 * 660)
        return round(fraction, 5), hashlib.sha256(rgba.tobytes()).hexdigest()


def collect(day, satellite="Aqua", attempts=2, refresh=False):
    path = IMAGES / f"Iraq_{satellite}_{day}.png"
    query = dict(SERVICE="WMS", VERSION="1.1.1", REQUEST="GetMap",
                 LAYERS=f"MODIS_{satellite}_CorrectedReflectance_TrueColor", STYLES="",
                 SRS="EPSG:4326", BBOX="37,27,51,38", WIDTH=840, HEIGHT=660,
                 FORMAT="image/png", TIME=day)
    url = ENDPOINT + urlencode(query)
    record = dict(date=day, satellite=satellite, source=url, label_status="unlabeled",
                  split="development" if day.startswith("2022") else "held_out")
    for attempt in range(attempts):
        try:
            cached = path.exists() and not refresh
            if cached:
                data = path.read_bytes()
            else:
                with urlopen(url, timeout=45) as response:
                    data = response.read()
            fraction, digest = inspect_png(data)
            if not cached:
                with NamedTemporaryFile(dir=IMAGES, suffix=".part", delete=False) as out:
                    out.write(data)
                Path(out.name).replace(path)
            return dict(record, file=path.relative_to(ROOT).as_posix(), bytes=len(data),
                        nonblack_visible_fraction=fraction, pixel_sha256=digest,
                        quality="review_low_coverage" if fraction < 0.75 else "candidate")
        except Exception as exc:
            if attempt == attempts - 1 or path.exists():
                return dict(record, quality="error", error=str(exc))
            time.sleep(2 ** attempt)


def main():
    IMAGES.mkdir(exist_ok=True)
    start, stop = date(2022, 1, 1), date(2024, 1, 1)
    days = [(start + timedelta(days=i)).isoformat() for i in range((stop-start).days)]
    seen = set()
    counts = {}
    manifest = ROOT / "imagery_manifest.jsonl"
    temporary = manifest.with_suffix(".partial")
    with ThreadPoolExecutor(max_workers=4) as pool, temporary.open("w", encoding="utf-8") as output:
        for i, row in enumerate(pool.map(collect, days), 1):
            if "pixel_sha256" in row:
                digest = row["pixel_sha256"]
                if digest in seen:
                    row["quality"] = "duplicate"
                seen.add(digest)
            status = row["quality"]
            counts[status] = counts.get(status, 0) + 1
            output.write(json.dumps(row) + "\n")
            if i % 50 == 0:
                output.flush()
                print(i, counts, flush=True)
    with temporary.open(encoding="utf-8") as journal:
        gaps = [row["date"] for line in journal if (row := json.loads(line))["quality"] != "candidate"]
    with temporary.open("a", encoding="utf-8") as output, ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(lambda day: collect(day, "Terra"), gaps):
            digest = row.get("pixel_sha256")
            if digest and digest in seen:
                row["quality"] = "duplicate"
            if digest:
                seen.add(digest)
            output.write(json.dumps(row) + "\n")
    temporary.replace(manifest)
    rows = update_index(manifest)
    print(counts, flush=True)
    return int(len({row["date"] for row in rows if "file" in row}) < len(days))


def update_index(manifest):
    rows = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines()]
    pairs = ROOT / "labels_v1/pairs.json"
    masks = {r["image"]:r["mask"] for r in json.loads(pairs.read_text())} if pairs.exists() else {}
    for day in ("2022-09-14", "2022-10-20"):
        mask = f"prototype/desert_check/{day}_background.png"
        if (ROOT / mask).is_file():
            masks[f"satellite_images/Iraq_Aqua_{day}.png"] = mask
    reviewed = {"2023-03-15","2023-03-16","2023-05-13","2023-05-14","2023-05-16",
                "2023-05-23","2023-05-24","2023-06-15","2023-07-03","2023-07-15","2023-08-15"}
    for row in rows:
        row.pop("mask", None)
        row["label_status"] = "unlabeled"
        if row.get("file") in masks:
            row.update(mask=masks[row["file"]], label_status="partial_mask")
        day = row["date"]
        row["split"] = ("reviewed" if day in reviewed or day == "2022-10-20"
                        else "development" if day.startswith("2022") else "held_out")
    tmp = manifest.with_suffix(".updated")
    tmp.write_text("".join(json.dumps(r)+"\n" for r in rows), encoding="utf-8")
    tmp.replace(manifest)
    for split in ("development", "reviewed", "held_out"):
        paths = [row["file"] for row in rows
                 if row["split"] == split and row["quality"] == "candidate"]
        (ROOT / f"{split}_images.txt").write_text(
            "".join(path + "\n" for path in paths), encoding="utf-8")
    return rows


if __name__ == "__main__":
    raise SystemExit(main())
