"""Audit the frozen prototype on visually selected, previously unused 2023 patches."""
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw
from dust_model import HERE, ROOT, MODEL, classify, read_scene

# Inclusive pixel boxes chosen from original scenes before viewing predictions.
# Cloud-edge boxes are diagnostic; they do not establish the air below was clear.
PATCHES = [
    ("2023-05-13", "thin dust", (392, 217, 435, 227)),
    ("2023-05-13", "thin dust", (365, 290, 402, 301)),
    ("2023-05-16", "bright desert", (190, 412, 312, 481)),
    ("2023-06-15", "bright desert", (205, 436, 340, 491)),
    ("2023-07-15", "bright desert", (179, 391, 319, 479)),
    ("2023-03-15", "cloud edge", (575, 440, 618, 466)),
    ("2023-05-23", "cloud edge", (158, 270, 184, 302)),
]


def main():
    out = HERE / "scene_check"
    out.mkdir(exist_ok=True)
    results = []
    sheet = Image.new("RGB", (540, len(PATCHES) * 110), "white")
    pen = ImageDraw.Draw(sheet)
    with np.load(MODEL, allow_pickle=False) as f:
        model = f["scale"], f["centers"]
    for i, (day, kind, box) in enumerate(PATCHES):
        image, features, valid = read_scene(ROOT / "satellite_images" / f"Iraq_Aqua_{day}.png")
        x, y, r, b = box
        roi = np.s_[y:b+1, x:r+1]
        pred = classify(features[roi], model)
        keep = valid[roi]
        results.append(dict(date=day, category=kind, box=box, valid=int(keep.sum()),
                            called_dust=int(pred[keep].sum())))
        frame = (x-12, y-12, r+13, b+13)
        before = image.crop(frame)
        after = before.copy()
        region = image.crop((x,y,r+1,b+1))
        red = Image.blend(region, Image.new("RGB", region.size, "red"), .55)
        after.paste(red, (12,12), Image.fromarray(((pred==1)&keep).astype("uint8")*255))
        for j, tile in enumerate([before, after]):
            ImageDraw.Draw(tile).rectangle((12,12,tile.width-13,tile.height-13), outline="cyan")
            tile.thumbnail((240,82))
            sheet.paste(tile,(j*260,i*110+20))
        pen.text((0,i*110), f"{day} {kind} | original (left), dust prediction in red (right)", fill="black")
    sheet.save(out / "review.png")
    (out / "results.json").write_text(json.dumps(dict(
        model_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(), patches=results),indent=2))
    for kind in dict.fromkeys(p["category"] for p in results):
        group=[p for p in results if p["category"]==kind]
        print(kind,sum(p["called_dust"] for p in group),sum(p["valid"] for p in group))


if __name__ == "__main__":
    main()
