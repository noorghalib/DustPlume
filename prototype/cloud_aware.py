"""Experimental cloud screen. Run with a scene path or --check for patch evaluation."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from dust_model import HERE, ROOT, MODEL, classify, read_scene

OUT = HERE / "cloud_aware"
# Visual patch interpretations, inclusive (left, top, right, bottom).
CASES = [
    ("2023-03-16", "cloud edge", (317, 211, 354, 226)),
    ("2023-05-24", "cloud edge", (200, 283, 233, 302)),
    ("2022-05-06", "thin dust", (399, 211, 436, 225)),
    ("2022-05-24", "thin dust", (548, 316, 575, 335)),
    ("2023-05-14", "visible desert", (218, 442, 307, 476)),
]


def predict(path, save=False):
    image, features, valid = read_scene(path)
    with np.load(MODEL, allow_pickle=False) as weights:
        base = classify(features, (weights["scale"], weights["centers"]))
    base[~valid] = 255
    screened = screen_clouds(base, features, valid)
    if save:
        OUT.mkdir(exist_ok=True)
        Image.fromarray(screened).save(OUT / f"{path.stem}_mask.png")
        overlay = image.copy()
        for value, color in [(1, "red"), (2, "deepskyblue")]:
            tint = Image.blend(image, Image.new("RGB", image.size, color), .5)
            overlay.paste(tint, mask=Image.fromarray((screened == value).astype("uint8") * 255))
        overlay.save(OUT / f"{path.stem}_overlay.png")
    return base, screened


def screen_clouds(base, features, valid):
    rgb = features[:, :, :3]
    low = rgb.min(axis=2)
    spread = np.ptp(rgb, axis=2)
    bright = (low >= 185) & (spread <= 38) & valid
    near = np.asarray(Image.fromarray(bright.astype("uint8")).filter(ImageFilter.MaxFilter(7))) > 0
    screened = base.copy()
    screened[valid & (bright | (near & (low >= 146) & (spread <= 52)))] = 2
    return screened


def check():
    rows = []
    for day, kind, (x,y,r,b) in CASES:
        path = ROOT / "satellite_images" / f"Iraq_Aqua_{day}.png"
        base, screened = predict(path, save=day == "2022-05-06")
        roi = np.s_[y:b+1, x:r+1]
        rows.append(dict(day=day, kind=kind, box=[x,y,r,b],
                         valid=int((base[roi]!=255).sum()), old_dust=int((base[roi]==1).sum()),
                         new_dust=int((screened[roi]==1).sum()), unclear=int((screened[roi]==2).sum())))
    (OUT / "check.json").write_text(json.dumps(rows, indent=2))
    for row in rows:
        print(row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("image", type=Path, nargs="?")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        check()
    else:
        predict(args.image, save=True)
