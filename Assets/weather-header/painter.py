"""A tiny renderer: light with a place in the world, then everything squeezed into one VGA palette with ordered dithering."""

import math

import numpy as np
from PIL import Image

W, SCALE, SS = 384, 2, 2  # art width, how much the GIF is enlarged, samples per pixel each way

B4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.47


def hexc(h):
    return np.array([int(h[i : i + 2], 16) for i in (1, 3, 5)]) / 255.0


def C(x):
    return hexc(x) if isinstance(x, str) else np.asarray(x, float)


def lerp(a, b, t):
    return a + (b - a) * t


def sm(a, b, x):
    """0 below a, 1 above b, smooth in between."""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


_rng = np.random.default_rng(7)
_N = _rng.random((256, 256))


def vnoise(x, y):
    """Smooth random bumps."""
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = x - xi, y - yi
    u = u * u * (3 - 2 * u)
    v = v * v * (3 - 2 * v)
    g = lambda a, b: _N[b & 255, a & 255]
    return lerp(lerp(g(xi, yi), g(xi + 1, yi), u), lerp(g(xi, yi + 1), g(xi + 1, yi + 1), u), v)


def fbm(x, y, o=4):
    """The same bumps at several sizes: clouds, grime, worn stone."""
    s = 0
    a = 0.5
    for i in range(o):
        s = s + a * vnoise(x * 2**i + 17 * i, y * 2**i + 31 * i)
        a /= 2
    return s / (1 - 0.5**o)


def cell(x, y):
    """One random value per brick."""
    return _N[np.floor(y).astype(int) & 255, np.floor(x).astype(int) & 255]


class Light:
    """Ambient from above, a sun or moon with a direction, and warm lamps with a place in the world."""

    def __init__(s, cond):
        n, k = cond["tod"] == "night", cond["sky"]
        s.night, s.kind = n, k
        gray = k in ("cloudy", "rain", "fog", "haze", "snow")
        if n:
            s.amb = C([0.105, 0.125, 0.27]) if not gray else C([0.13, 0.14, 0.235])
            s.dir = C([0.10, 0.14, 0.27]) * (0 if gray else 1)
            s.fogc = C([0.12, 0.135, 0.27]) if not gray else C([0.17, 0.17, 0.27])
        else:
            s.amb = C([0.50, 0.57, 0.72]) if not gray else C([0.60, 0.645, 0.70])
            s.dir = C([0.80, 0.66, 0.42]) * (0 if gray else 1)
            s.fogc = C([0.66, 0.77, 0.88]) if not gray else C([0.60, 0.64, 0.68])
        s.fogd = {"fog": 0.05, "haze": 0.03, "rain": 0.014, "snow": 0.018}.get(k, 0.004)
        s.wet = k in ("rain", "fog")
        s.lamps = []

    def shade(s, alb, P, n, sunvis=1.0, sd=(-0.55, 0.62, -0.56)):
        nl = max(0, sum(a * b for a, b in zip(n, sd)))
        sv = np.asarray(sunvis, float)
        sv = sv[..., None] if sv.ndim else sv
        out = np.broadcast_to(s.amb * (0.8 + 0.2 * max(0, n[1])) + s.dir * nl * sv, alb.shape).copy()
        for lp, col, r in s.lamps:
            d = [lp[i] - P[i] for i in range(3)]
            d2 = d[0] ** 2 + d[1] ** 2 + d[2] ** 2
            dd = np.sqrt(d2) + 1e-3
            nd = (n[0] * d[0] + n[1] * d[1] + n[2] * d[2]) / dd
            out = out + col * (np.clip(0.25 + 0.75 * nd, 0, 1) / (1 + d2 / (r * r)) * np.exp(-d2 / (r * r * 14)))[..., None]
        return alb * out

    def fog(s, c, Z):
        return lerp(s.fogc, c, np.exp(-np.maximum(Z, 0) * s.fogd)[..., None])


def over(dst, src, a):
    return dst * (1 - a[..., None]) + src * a[..., None]


def down(a, ss=SS):
    h, w = a.shape[0] // ss, a.shape[1] // ss
    return a[: h * ss, : w * ss].reshape(h, ss, w, ss, *a.shape[2:]).mean((1, 3))


# ---------------------------------------------------------------- palette
def tone(c, sat=1.25, gain=1.0):
    """Richer colors, and a soft limit at the top so lamps glow instead of turning flat."""
    g = (c * [0.3, 0.59, 0.11]).sum(-1, keepdims=True)
    c = np.maximum(g + (c - g) * sat, 0) * gain
    return np.where(c < 0.7, c, 0.7 + 0.3 * (1 - np.exp(-(np.maximum(c, 0.7) - 0.7) / 0.3)))


def vga(c):
    return np.round(np.clip(c, 0, 1) * 63) / 63


class Palette:
    """Up to 255 colors the VGA could show (6 bits each for red, green and blue). The scene gets most of them first,
    then add() hands out the rest to sprites and text."""

    def __init__(s, imgs, n):
        flat = np.concatenate([vga(i).reshape(-1, 3) for i in imgs])
        k = int(math.ceil(len(flat) / 512))
        pad = np.concatenate([flat, np.repeat(flat[-1:], k * 512 - len(flat), 0)])
        im = Image.fromarray((pad.reshape(k, 512, 3) * 255).round().astype("uint8"))
        q = im.quantize(n, method=Image.Quantize.MEDIANCUT, kmeans=4)
        p = np.array(q.getpalette()[: n * 3]).reshape(-1, 3) / 255.0
        s.cols = [tuple(int(round(v * 63)) for v in c) for c in p]
        s.cols = list(dict.fromkeys(s.cols))
        s.nbg = len(s.cols)
        s.map = {c: i for i, c in enumerate(s.cols)}

    def add(s, c):
        c = C(c)
        k = tuple(int(round(min(1, max(0, v)) * 63)) for v in c)
        if k in s.map:
            return s.map[k]
        if len(s.cols) < 250:
            s.map[k] = len(s.cols)
            s.cols.append(k)
            return s.map[k]
        a = np.array(s.cols)
        i = int(((a - np.array(k)) ** 2 * [0.3, 0.59, 0.11]).sum(1).argmin())
        s.map[k] = i
        return i

    def fit(s, img, amp):
        """Snap a picture to the scene's colors, with a 4 x 4 dither pattern of strength amp to blend between them."""
        h, w = img.shape[:2]
        b = np.tile(B4, (h // 4 + 2, w // 4 + 2))[:h, :w]
        wt = np.sqrt([0.3, 0.55, 0.15])  # the eye is most sensitive to green
        x = (np.clip(img + b[..., None] * amp, 0, 1).reshape(-1, 3) * wt).astype(np.float32)
        pal = (np.array(s.cols[: s.nbg]) / 63.0 * wt).astype(np.float32)
        out = ((pal**2).sum(1) - 2 * x @ pal.T).argmin(1).astype(np.uint8)  # nearest color
        return out.reshape(h, w)

    def bytes(s):
        f = [round(v * 255 / 63) for c in s.cols for v in c]
        return bytes(f + [0] * (768 - len(f)))


def save_gif(frames, palette, out, ms):
    """Frames are arrays of palette numbers. Unchanged pixels become transparent, so each frame stores only what moved."""
    TR, ims, prev = 255, [], None
    for f in frames:
        q = f if prev is None else np.where(f == prev, TR, f)
        prev = f
        im = Image.fromarray(np.repeat(np.repeat(q, SCALE, 0), SCALE, 1).astype("uint8"), "P")
        im.putpalette(palette)
        if ims:
            im.info["transparency"] = TR
        ims.append(im)
    # palette= makes all frames share one color table; without it Pillow stores the same table again in every frame
    ims[0].save(
        out,
        save_all=True,
        append_images=ims[1:],
        duration=ms,
        loop=0,
        disposal=1,
        optimize=False,
        transparency=TR,
        palette=palette,
    )
