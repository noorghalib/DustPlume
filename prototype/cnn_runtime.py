"""Tiled inference for the trained DustPlume RGB CNN."""
from pathlib import Path
import numpy as np
from cloud_aware import screen_clouds
from dust_model import read_scene

MODEL = Path(__file__).resolve().parent / "cnn_comparison" / "cnn.npz"


def patches(padded, y, x):
    return (np.concatenate([padded[y+i, x+j] for i in (0, 2, 4)
                            for j in (0, 2, 4)], axis=-1).astype("float32") - 150) / 50


def cnn(x, params):
    w,b,v,c = params
    return (np.maximum(x@w+b,0)@v+c>0).astype("uint8")


def predict(path):
    image, features, valid = read_scene(path)
    padded = np.pad(np.asarray(image), ((2,2),(2,2),(0,0)), mode="edge")
    mask = np.empty(valid.shape, dtype="uint8")
    with np.load(MODEL, allow_pickle=False) as weights:
        params = [weights[k] for k in ("w","b","v","c")]
    x = np.arange(image.width)[None, :]
    for top in range(0, image.height, 24):
        y = np.arange(top,min(top+24,image.height))[:,None]
        mask[top:top+len(y)] = cnn(patches(padded,y,x),params)
    mask[~valid] = 255
    return screen_clouds(mask, features, valid)
