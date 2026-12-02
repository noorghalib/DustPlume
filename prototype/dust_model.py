"""Train: python dust_model.py train ; predict: python dust_model.py predict IMAGE"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODEL = HERE / "dust_model.npz"


def read_scene(path):
    with Image.open(path) as source:
        rgba = source.convert("RGBA")
        image = rgba.convert("RGB")
        valid = np.asarray(rgba.getchannel("A")) > 0
    rgb = np.asarray(image)
    valid &= rgb.max(axis=2) > 0
    # Smooth dust and textured ground can have similar RGB colors.
    gray = image.convert("L")
    smooth = np.asarray(gray.filter(ImageFilter.BoxBlur(3)), dtype=np.int16)
    difference = np.abs(np.asarray(gray, dtype=np.int16) - smooth).astype("uint8")
    texture = np.asarray(Image.fromarray(difference).filter(ImageFilter.BoxBlur(4)))
    return image, np.dstack((rgb, texture)), valid


def fit(samples):
    rng = np.random.default_rng(17)
    groups = [np.concatenate([x[y == label] for x, y in samples]) for label in (0, 1)]
    size = min(16000, *(len(group) for group in groups))
    groups = [g[rng.choice(len(g), size, replace=False)].astype("float32") for g in groups]
    scale = np.maximum(np.concatenate(groups).std(axis=0), 1).astype("float32")
    centers = []
    for group in groups:
        group /= scale
        means = group[rng.choice(size, 12, replace=False)].copy()
        for _ in range(24):
            dist = ((group[:, None, :] - means) ** 2).sum(axis=2)
            assignment = dist.argmin(axis=1)
            for k in range(len(means)):
                selected = group[assignment == k]
                if len(selected):
                    means[k] = selected.mean(axis=0)
        centers.append(means)
    return scale, np.stack(centers)


def classify(features, model):
    scale, centers = model
    flat = features.reshape(-1, len(scale))
    result = np.empty(len(flat), dtype="uint8")
    for start in range(0, len(flat), 4096):
        block = flat[start:start + 4096].astype("float32") / scale
        distances = [((block[:, None, :] - group) ** 2).sum(axis=2).min(axis=1)
                     for group in centers]
        result[start:start + len(block)] = distances[1] < distances[0]
    return result.reshape(features.shape[:-1])


def train():
    inventory = [json.loads(line) for line in (ROOT / "imagery_manifest.jsonl").read_text().splitlines()]
    rows = [r for r in inventory if r["quality"] == "candidate" and r["split"] == "development"
            and r.get("mask")]
    if not rows:
        raise ValueError("No eligible training masks. Refresh the imagery index before training.")
    samples = []
    for row in rows:
        _, features, valid = read_scene(ROOT / row["file"])
        with Image.open(ROOT / row["mask"]) as mask:
            y = np.array(mask)
        if y.shape != valid.shape or not np.isin(y, [0, 1, 255]).all() or np.any((y != 255) & ~valid):
            raise ValueError(f"Invalid or misaligned training mask: {row['mask']}")
        take = valid & (y != 255)
        samples.append((features[take], y[take]))
    # Diagnostic patch check only; the final model subsequently includes this date.
    hold = next(i for i, r in enumerate(rows) if r["date"] == "2022-05-16")
    model = fit(samples[:hold] + samples[hold + 1:])
    x, y = samples[hold]
    pred = classify(x, model)
    print("May 16 annotated pixels only, held out during this check:")
    for label in (0, 1):
        print(f"True class {label}: predicted background/dust", np.bincount(pred[y == label], minlength=2))
    scale, centers = fit(samples)
    np.savez(MODEL, scale=scale, centers=centers)
    print("Final model trained on", len(rows), "scenes:", MODEL)


def predict(path):
    image, features, valid = read_scene(path)
    with np.load(MODEL, allow_pickle=False) as data:
        mask = classify(features, (data["scale"], data["centers"]))
    mask[~valid] = 255
    out = HERE / "predictions"
    out.mkdir(exist_ok=True)
    Image.fromarray(mask).save(out / (path.stem + "_mask.png"))
    red = Image.blend(image, Image.new("RGB", image.size, "red"), 0.45)
    overlay = Image.composite(red, image, Image.fromarray((mask == 1).astype("uint8") * 255))
    overlay.save(out / (path.stem + "_overlay.png"))
    print("Predicted dust / valid pixels:", int((mask == 1).sum()), "/", int(valid.sum()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("train")
    commands.add_parser("predict").add_argument("image", type=Path)
    args = parser.parse_args()
    if args.command == "train":
        train()
    else:
        predict(args.image)
