# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""The painted part of the Pomegr backgrounds: sky gradient, thin clouds, stars.

Everything is a function of direction, so the same sky lights the Blender scene,
shows up in the lake and is painted straight into the final cube faces at full
resolution. Directions use the app's axes: +x right, +y up, -z ahead.
Colours are linear RGB.
"""
import numpy as np

PRESETS = {
    # Afterglow ahead, pomegranate red to plum, almost black overhead.
    "dusk": dict(
        glow=[(0.000, (0.80, 0.235, 0.135)), (0.045, (0.62, 0.138, 0.105)), (0.120, (0.33, 0.060, 0.084)),
              (0.260, (0.120, 0.027, 0.058)), (0.480, (0.040, 0.014, 0.037)), (0.750, (0.0130, 0.0075, 0.0205)),
              (1.000, (0.0070, 0.0052, 0.0135))],
        back=[(0.000, (0.070, 0.033, 0.062)), (0.100, (0.050, 0.023, 0.050)), (0.260, (0.026, 0.0135, 0.034)),
              (0.480, (0.0145, 0.0085, 0.023)), (0.750, (0.0085, 0.0060, 0.0158)), (1.000, (0.0070, 0.0052, 0.0135))],
        clouds=1.35, cloud_light=(1.30, 0.300, 0.220), cloud_dark=(0.046, 0.021, 0.042),
        exposure=0.78, stars=5200, star_gain=0.75, star_fade=(0.16, 0.55), milky=0.25),
    # Same lake later on: no glow to speak of, full sky.
    "night": dict(
        glow=[(0.000, (0.050, 0.030, 0.050)), (0.060, (0.034, 0.021, 0.041)), (0.160, (0.018, 0.0135, 0.031)),
              (0.400, (0.0082, 0.0078, 0.0200)), (1.000, (0.0036, 0.0040, 0.0105))],
        back=[(0.000, (0.022, 0.020, 0.038)), (0.160, (0.0120, 0.0115, 0.0255)), (0.400, (0.0068, 0.0070, 0.0175)),
              (1.000, (0.0036, 0.0040, 0.0105))],
        clouds=0.22, cloud_light=(0.050, 0.030, 0.045), cloud_dark=(0.010, 0.009, 0.016),
        exposure=1.0, stars=11000, star_gain=0.85, star_fade=(0.05, 0.28), milky=1.0),
}

_rng = np.random.default_rng(20270101)
_PERM = _rng.permutation(256).astype(np.int32)
_PERM = np.concatenate([_PERM, _PERM, _PERM])
_GRAD = _rng.normal(size=(256, 3)).astype(np.float32)
_GRAD /= np.linalg.norm(_GRAD, axis=1, keepdims=True)


_GX, _GY, _GZ = (_GRAD[:, i].copy() for i in range(3))
_BLOCK = 16384                   # small blocks stay in the processor cache, several times faster


def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def _noise_block(x, y, z):
    fx, fy = np.floor(x), np.floor(y)
    xi, yi, xf, yf = fx.astype(np.int32) & 255, fy.astype(np.int32) & 255, x - fx, y - fy
    u, v = _fade(xf), _fade(yf)
    flat = np.ndim(z) == 0       # a constant z: four corners instead of eight
    if flat:
        layers = ((int(z * 7) & 255, None, None),)
    else:
        fz = np.floor(z)
        zi, zf = fz.astype(np.int32) & 255, z - fz
        w = _fade(zf)
        layers = ((zi, zf, 1 - w), (zi + 1, zf - 1, w))
    out = 0
    for dx in (0, 1):
        a = _PERM[xi + dx]
        gx, wx = xf - dx, (u if dx else 1 - u)
        for dy in (0, 1):
            b = _PERM[a + yi + dy]
            gy, wy = yf - dy, wx * (v if dy else 1 - v)
            for zk, gz, wz in layers:
                h = _PERM[b + zk]
                d = _GX[h] * gx + _GY[h] * gy
                out = out + (d * wy if flat else (d + _GZ[h] * gz) * wy * wz)
    return out


def noise(x, y, z):
    """Gradient noise, roughly -0.7..0.7."""
    flat = np.ndim(z) == 0
    x, y = np.broadcast_arrays(x, y)
    shape = x.shape
    x, y = np.ravel(x).astype(np.float32), np.ravel(y).astype(np.float32)
    z = z if flat else np.ravel(np.broadcast_to(z, shape)).astype(np.float32)
    out = np.empty(x.size, np.float32)
    for i in range(0, x.size, _BLOCK):
        s = slice(i, i + _BLOCK)
        out[s] = _noise_block(x[s], y[s], z if flat else z[s])
    return out.reshape(shape)


def fbm(x, y, z, octaves=5, gain=0.5, lac=2.03):
    a, s, t = 1.0, 0.0, 0.0
    for i in range(octaves):
        s = s + a * noise(x + 17.3 * i, y - 9.1 * i, z + 4.7 * i)
        t += a
        a *= gain
        x, y, z = x * lac, y * lac, z * lac
    return s / t


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _ramp(stops, t):
    xs = np.array([s[0] for s in stops])
    return np.stack([np.exp(np.interp(t, xs, np.log([s[1][c] for s in stops]))) for c in range(3)], -1).astype(np.float32)


def _glow_side(d):
    """1 straight ahead, 0 behind."""
    h = np.maximum(np.hypot(d[..., 0], d[..., 2]), 1e-4)
    a = -d[..., 2] / h
    return smooth(-0.75, 1.0, a) ** 1.5


def gradient(d, preset):
    p = PRESETS[preset]
    up = np.clip(d[..., 1], 0, 1)
    t = np.arcsin(up) / (np.pi / 2)
    k = _glow_side(d)[..., None]
    return _ramp(p["glow"], t) * k + _ramp(p["back"], t) * (1 - k)


def clouds(d, preset):
    """Thin streaks on a flat layer above the lake: colour (premultiplied) and cover."""
    p = PRESETS[preset]
    up = np.clip(d[..., 1], 0, 1)
    q = 1.0 / (up + 0.10)
    x, z = d[..., 0] * q, d[..., 2] * q
    wx = fbm(x * 0.35, z * 0.35, 3.1, 3)
    n = fbm(x * 0.34 + wx * 1.3, z * 1.25 + wx * 0.9, 7.7, 6, 0.55)
    big = fbm(x * 0.16, z * 0.22, 1.9, 3)
    a = smooth(0.00, 0.34, n + 0.55 * big + 0.04)
    a = np.clip(a * smooth(0.03, 0.12, up) * (1 - smooth(0.30, 0.66, up)) * p["clouds"] * 0.62, 0, 0.9)
    lit = (_glow_side(d) ** 1.6) * np.exp(-up * 4.2)
    c = np.array(p["cloud_dark"], np.float32) + lit[..., None] * np.array(p["cloud_light"], np.float32) * 0.75
    return c * a[..., None], a


_MW_POLE = np.array([0.62, 0.42, 0.66]) / np.linalg.norm([0.62, 0.42, 0.66])


def _band(d):
    return np.exp(-(d @ _MW_POLE.astype(np.float32) / 0.17) ** 2)


def milky_way(d, preset):
    p = PRESETS[preset]
    x, y, z = d[..., 0], d[..., 1], d[..., 2]
    b = _band(d)
    n = fbm(x * 3.1, y * 3.1, z * 3.1, 6, 0.58)
    dust = smooth(-0.02, 0.30, fbm(x * 4.3 + 9, y * 4.3, z * 4.3, 6, 0.6) + 0.25 * (b - 0.55))
    v = b * (0.55 + 1.5 * n) * (1 - 0.72 * dust)
    return np.clip(v, 0, None) * smooth(0.06, 0.45, y) * p["milky"]


_MW_COLOUR = np.array([0.0270, 0.0215, 0.0370], np.float32)


def soft_parts(d, preset):
    """The slow, blurry part of the sky as five channels: cloud colour, cloud cover, Milky Way.
    It has no fine detail, so it can be worked out on a coarse grid and scaled up."""
    d = d.astype(np.float32)
    c, a = clouds(d, preset)
    return np.concatenate([c, a[..., None], milky_way(d, preset)[..., None]], -1)


def sky(d, preset, soft=None):
    """Everything but the single stars."""
    d = d.astype(np.float32)
    s = soft_parts(d, preset) if soft is None else soft
    return gradient(d, preset) * (1 - s[..., 3:4]) + s[..., :3] + s[..., 4:5] * _MW_COLOUR


def star_list(preset):
    """Directions, linear colours. The same list for every face, so nothing breaks at the seams."""
    p = PRESETS[preset]
    rng = np.random.default_rng(7)
    n = p["stars"]
    v = rng.normal(size=(n * 6, 3))
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    keep = rng.random(len(v)) < 0.16 + 0.84 * _band(v.astype(np.float32)) * min(1, 0.4 + p["milky"])
    v = v[(v[:, 1] > 0.02) & keep][:n]
    m = rng.random(len(v))
    flux = 0.045 * m ** (-0.62)                      # many faint ones, few bright ones
    flux = np.minimum(flux, 2.6) * p["star_gain"]
    flux *= smooth(*p["star_fade"], v[:, 1])
    t = rng.random(len(v))[:, None]
    warm, cold = np.array([1.0, 0.80, 0.62]), np.array([0.72, 0.84, 1.0])
    col = np.where(t < 0.3, 0.5 * warm + 0.5, cold * 0.6 + 0.4)
    return v, col * flux[:, None]
