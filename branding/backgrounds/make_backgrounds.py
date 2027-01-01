# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Puts the sky behind the rendered lake and writes the six cube faces the app loads.

python3 make_backgrounds.py <dir with the .npy files> <preset>          -> app/src/main/assets
python3 make_backgrounds.py <dir with the .npy files> <preset> --preview -> <dir>/<preset>_pano.png
Needs numpy and Pillow.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sky as S  # noqa: E402

FACES = {
    "posx": ((1, 0, 0), (0, 0, -1), (0, -1, 0)), "negx": ((-1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "posy": ((0, 1, 0), (1, 0, 0), (0, 0, 1)), "negy": ((0, -1, 0), (1, 0, 0), (0, 0, -1)),
    "posz": ((0, 0, 1), (1, 0, 0), (0, -1, 0)), "negz": ((0, 0, -1), (-1, 0, 0), (0, -1, 0)),
}


def splat(img, px, py, colours, radius):
    """Adds stars as small round dots, placed between pixels where needed."""
    h, w, _ = img.shape
    k = int(math.ceil(radius * 3))
    ix, iy = np.floor(px).astype(int), np.floor(py).astype(int)
    for oy in range(-k, k + 1):
        for ox in range(-k, k + 1):
            x, y = ix + ox, iy + oy
            ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
            g = np.exp(-((x + .5 - px) ** 2 + (y + .5 - py) ** 2) / (2 * radius ** 2))
            np.add.at(img, (y[ok], x[ok]), (colours * g[:, None])[ok])


def enlarge(soft, pad, w, h):
    sh, sw, n = soft.shape
    box = (pad, pad, sw - pad, sh - pad)
    return np.stack([np.asarray(Image.fromarray(soft[..., i]).resize((w, h), Image.BICUBIC, box)) for i in range(n)], -1)


def finish(rgba, d, soft, star_xy, radius, preset, seed):
    col = S.sky(d, preset, soft).astype(np.float32)
    px, py, c = star_xy
    splat(col, px, py, c.astype(np.float32), radius)
    a = np.clip(rgba[..., 3:4], 0, 1)
    lin = np.clip(rgba[..., :3] + col * (1 - a), 0, None) * S.PRESETS[preset]["exposure"]
    lin = np.where(lin > 0.7, 0.7 + 0.3 * np.tanh((lin - 0.7) / 0.3), lin)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.maximum(lin, 1e-6) ** (1 / 2.4) - 0.055) * 255
    # Dark gradients show steps in 8 bits. A little triangular noise hides them.
    rng = np.random.default_rng(seed)
    srgb += (rng.random(srgb.shape[:2] + (1,)) - rng.random(srgb.shape[:2] + (1,))) * 0.9
    return Image.fromarray(np.clip(srgb + 0.5, 0, 255).astype(np.uint8))


def face_directions(name, n, pad=0):
    f, s, t = (np.array(v, float) for v in FACES[name])
    u = (np.arange(-pad, n + pad) + .5) / n * 2 - 1
    uu, vv = np.meshgrid(u, u)
    d = f + uu[..., None] * s + vv[..., None] * t
    return (d / np.linalg.norm(d, axis=-1, keepdims=True)).astype(np.float32)


def face(name, src, preset):
    rgba = np.load(f"{src}/{preset}_{name}.npy")
    n, pad = rgba.shape[0], 3
    if name == "negy":                                      # all water, no sky in it
        soft = np.zeros((n, n, 5), np.float32)
    else:
        soft = enlarge(S.soft_parts(face_directions(name, n // 4, pad), preset), pad, n, n)
    f, s, t = (np.array(v, float) for v in FACES[name])
    v, c = S.star_list(preset)
    w = v @ f
    with np.errstate(all="ignore"):
        x, y = ((v @ s / w + 1) / 2 * n), ((v @ t / w + 1) / 2 * n)
    ok = (w > 0.3) & (abs(x - n / 2) < n / 2 + 4) & (abs(y - n / 2) < n / 2 + 4)
    return finish(rgba, face_directions(name, n), soft, (x[ok], y[ok], c[ok]), 0.62, preset, sum(map(ord, name)))


def pano(src, preset):
    rgba = np.load(f"{src}/{preset}_pano.npy")
    h, w, _ = rgba.shape

    def directions(w, h):
        lat = (0.5 - (np.arange(h) + .5) / h) * math.pi
        lon = ((np.arange(w) + .5) / w - .5) * 2 * math.pi
        lon, lat = np.meshgrid(lon, lat)
        return np.stack([np.sin(lon) * np.cos(lat), np.sin(lat), -np.cos(lon) * np.cos(lat)], -1).astype(np.float32)

    soft = enlarge(S.soft_parts(directions(w // 4, h // 4), preset), 0, w, h)
    v, c = S.star_list(preset)
    x = (np.arctan2(v[:, 0], -v[:, 2]) / (2 * math.pi) + .5) * w
    y = (0.5 - np.arcsin(v[:, 1]) / math.pi) * h
    return finish(rgba, directions(w, h), soft, (x, y, c), 0.5, preset, 1)


def write_face(job):
    name, src, preset, out = job
    path = f"{out}/{name}.jpg"
    face(name, src, preset).save(path, quality=98, subsampling=0, optimize=True)
    return f"{name} {os.path.getsize(path) // 1024} KB"


if __name__ == "__main__":
    src, preset = sys.argv[1], sys.argv[2]
    if "--preview" in sys.argv:
        pano(src, preset).save(f"{src}/{preset}_pano.png")
    else:
        from multiprocessing import Pool
        out = os.path.join(HERE, "../../app/src/main/assets/cubemap", preset)
        os.makedirs(out, exist_ok=True)
        with Pool(3) as pool:
            print("\n".join(pool.map(write_face, [(n, src, preset, out) for n in FACES])))
        # Picture for the settings: straight ahead. Cube faces are mirrored, so turn it back.
        ahead = Image.open(f"{out}/negz.jpg").transpose(Image.FLIP_LEFT_RIGHT)
        n = ahead.width
        ahead.crop((n // 5, n // 5 - n // 20, n - n // 5, n - n // 5 - n // 20)).resize((256, 256), Image.LANCZOS).save(
            os.path.join(HERE, f"../../app/src/main/res/drawable/environment_{preset}.jpg"), quality=90)
