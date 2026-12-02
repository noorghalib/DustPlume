"""Train an experimental CNN, then compare frozen weights on prior audit regions."""
import csv
import json
from collections import defaultdict
from unittest.mock import patch

from compare_cnn import ROOT, HERE, np, Image, train, padded, patches
from dust_model import read_scene
import cnn_runtime

OUT = HERE / "edge_candidate"
AUDIT = HERE / "accuracy_check"

# Visual labels on 2022 development imagery. Boxes are inclusive.
# Zero means no visible dust here, including cloud fringes.
EXAMPLES = {
    "2022-05-06": [(1,399,211,436,225)],
    "2022-05-24": [(1,548,316,575,335)],
    "2022-08-22": [(1,355,193,381,211), (1,393,250,413,258)],
    "2022-08-21": [(0,557,214,601,253), (0,706,243,742,281)],
    "2022-12-01": [(0,99,215,147,238), (0,163,330,210,355)],
}


def train_candidate():
    samples = []
    included = set()
    for line in (ROOT / "imagery_manifest.jsonl").read_text().splitlines():
        row = json.loads(line)
        day = row["date"]
        if row["split"] != "development" or row["quality"] != "candidate":
            continue
        if not row.get("mask") and day not in EXAMPLES:
            continue
        im, _, valid = read_scene(ROOT / row["file"])
        labels = np.full(valid.shape, 255, dtype=np.uint8)
        if row.get("mask"):
            with Image.open(ROOT / row["mask"]) as mask:
                labels = np.array(mask)
        for label, x, y, right, bottom in EXAMPLES.get(day, []):
            labels[y:bottom+1, x:right+1] = label
            included.add(day)
        y, x = np.where(valid & (labels != 255))
        samples.append((patches(padded(im), y, x), labels[y, x]))
    assert included == set(EXAMPLES)
    params = train(samples)
    OUT.mkdir(exist_ok=True)
    np.savez(OUT / "cnn.npz", **dict(zip(("w","b","v","c"), params)))


def compare():
    result = []
    totals = defaultdict(lambda: [0, 0, 0])
    for filename in ("edge-regions.csv", "regions.csv"):
        with (AUDIT / filename).open() as source:
            regions = list(csv.DictReader(source))
        for day in sorted({r["date"] for r in regions}):
            path = AUDIT / f"{day}.png"
            if not path.exists():
                path = ROOT / "satellite_images" / f"Iraq_Aqua_{day}.png"
            original = cnn_runtime.predict(path)
            with patch.object(cnn_runtime, "MODEL", OUT / "cnn.npz"):
                candidate = cnn_runtime.predict(path)
            for r in regions:
                if r["date"] != day:
                    continue
                x, y, w, h = (int(r[k]) for k in ("x", "y", "width", "height"))
                region = np.s_[y:y+h, x:x+w]
                assert all(np.isin(m[region], [0,1,2]).all() for m in (original,candidate))
                ref = r.get("region") or r["reference"]
                counts = [w*h, int((original[region]==1).sum()), int((candidate[region]==1).sum())]
                totals[ref] = [a+b for a,b in zip(totals[ref],counts)]
                result.append([day, ref, x, y, w, h, *counts])
    with (OUT / "comparison.csv").open("w", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(["date","visual_reference","x","y","width","height","pixels","original_dust","candidate_dust"])
        writer.writerows(result)
    print(dict(totals))


if __name__ == "__main__":
    train_candidate()
    compare()
