"""The background: a French Quarter street in one-point perspective, with St. Louis Cathedral at the end of it.

Every wall, gallery and paving stone is worked out from its place in the street, in metres, so the lamps and the sun
light them properly. render(cond) returns the picture as floating point colors; scene.py puts the game on top.
"""

import math, random

import numpy as np
from PIL import Image, ImageDraw

from painter import C, Light, SS, W, cell, down, fbm, lerp, over, sm, vnoise

H = 156
CX, HY, F, EYE = 212.0, 82.0, 262.0, 2.7
# the houses on each side: from, to (metres away), wall, shutters, roof height, has a gallery, is brick
LEFT = [
    (4, 13.6, "#c98a5e", "#2f5a48", 9.6, 1, 0),
    (13.6, 21, "#8f4a3a", "#27483c", 8.8, 1, 1),
    (21, 29, "#d9c48a", "#3f5f7a", 9.4, 0, 0),
    (29, 38, "#b4707a", "#33513c", 8.4, 1, 0),
    (38, 48, "#86a08c", "#5a3a30", 9.6, 0, 0),
    (48, 62, "#c9a06a", "#2f4a48", 8.6, 1, 0),
]
RIGHT = [
    (4, 12.4, "#7f9fa6", "#7a3a2c", 8.8, 1, 0),
    (12.4, 20, "#dcb678", "#2c5a4a", 9.8, 1, 0),
    (20, 27, "#a85a48", "#2a4438", 8.2, 0, 1),
    (27, 37, "#c9b8d0", "#3a4f68", 9.2, 1, 0),
    (37, 47, "#cf8a62", "#2f5442", 8.6, 1, 0),
    (47, 62, "#a8a88a", "#4a3c34", 9.4, 0, 0),
]
XW, XG, YG = 6.4, 4.7, 3.55  # walls and gallery edges, metres from the middle; height of the upper floor
SNOW = C("#eef2fa")
LAMPS = [(-4.75, 3.0, 15.6), (4.75, 3.0, 11.4), (-4.75, 3.0, 24.5), (4.75, 3.0, 30.0), (-4.75, 3.0, 40.0), (4.75, 3.0, 46.0)]
WARM = C([1.0, 0.60, 0.24])


def wall(Z, Y, side, L):
    """Color, window light and coverage of a row of house fronts, at distance Z and height Y."""
    alb = np.zeros(Z.shape + (3,))
    em = np.zeros_like(alb)
    a = np.zeros(Z.shape)
    grime = fbm(Z * 1.3 + side * 9, Y * 1.1, 4)
    fine = fbm(Z * 7, Y * 7 + side * 5, 3)
    for k, (z0, z1, wc, sc, top, gal, brick) in enumerate(LEFT if side < 0 else RIGHT):
        m = (Z >= z0) & (Z < z1) & (Y < top) & (Y >= 0)
        if not m.any():
            continue
        z, y = Z[m], Y[m]
        c = np.broadcast_to(C(wc), z.shape + (3,)).copy()
        if brick:
            row = np.floor(y / 0.16)
            mort = ((y / 0.16) % 1 < 0.16) | (((z / 0.42) + row * 0.5) % 1 < 0.08)
            c *= (0.82 + 0.34 * cell(z / 0.42 + row * 0.5, row))[:, None]
            c[mort] = lerp(c[mort], C("#c0a898"), 0.35)
        c *= (0.72 + 0.5 * grime[m] * 0.9 + 0.12 * fine[m])[:, None]
        # plaster fallen away near the ground, showing brick
        if not brick:
            hole = (grime[m] > 0.62) & (y < 3) & (cell(z * 0.31, y * 0 + k) > 0.2)
            row = np.floor(y / 0.16)
            bc = C("#9c5540") * (0.8 + 0.3 * cell(z / 0.42 + row * 0.5, row))[:, None]
            bc[(y / 0.16) % 1 < 0.18] *= 1.35
            c[hole] = bc[hole]
        w = z1 - z0
        n = max(3, round(w / 2.5))
        b = (z - z0) / w * n
        bi = np.floor(b).astype(int)
        s = (b % 1) - 0.5
        bw = w / n
        e = np.zeros_like(c)
        for y0, y1, fl in ((0.18, 2.95, 0), (3.75, 6.5, 1)):
            hw = 0.62 / bw
            op = (np.abs(s) < hw) & (y > y0) & (y < y1)
            fr = (np.abs(s) < hw + 0.12 / bw) & (y > y0) & (y < y1 + 0.16) & ~op
            sh = (np.abs(s) >= hw + 0.06 / bw) & (np.abs(s) < hw + 0.62 / bw) & (y > y0 + 0.05) & (y < y1)
            c[fr] = C("#e8dcc4") * 0.9
            slat = 0.62 + 0.5 * ((y / 0.13) % 1 > 0.45)
            c[sh] = (C(sc) * slat[:, None])[sh]
            c[sh & ((np.abs(np.abs(s) - hw - 0.06 / bw) < 0.05 / bw) | (np.abs(np.abs(s) - hw - 0.6 / bw) < 0.05 / bw))] = (
                C(sc) * 0.62
            )
            lit = np.array([_lit(k, i, fl, side) for i in range(n + 1)])[np.clip(bi, 0, n)]
            pane = (
                (np.abs(s * bw) < 0.045)
                | (np.abs(np.abs(s * bw) - 0.60) < 0.05)
                | (np.abs((y - y0) % 0.72 - 0.36) < 0.035)
                | (y < y0 + 0.45)
            )
            c[op] = C("#26303a")
            c[op & pane] = C("#d8ccb0") * 0.8
            g = (0.62 + 0.38 * (1 - (y - y0) / (y1 - y0))) * (0.85 + 0.3 * fbm(z * 2 + k, y * 1.5, 2))
            e[op & ~pane & lit] = (C([1.0, 0.66, 0.26]) * g[:, None])[op & ~pane & lit]
            e[op & pane & lit] += C([0.16, 0.09, 0.03])
        co = y > top - 0.5
        c[co] = C("#e6d6b8") * (0.7 + 0.3 * (((y[co] - top) / 0.17) % 1 > 0.4))[:, None]
        c[(y > top - 0.62) & ~co] *= 0.45
        c[(y > 3.2) & (y < 3.42)] = C("#e6d6b8") * 0.8
        c[np.abs(z - z1) < 0.07] *= 0.5
        c[y < 0.3] *= 0.6
        alb[m] = c
        em[m] = e
        a[m] = 1
    return alb, em, a


def _lit(k, i, fl, side):
    """Is somebody home? The same windows every time."""
    return random.Random(k * 31 + i * 7 + fl * 3 + (side > 0) * 101).random() < (0.62 if fl == 0 else 0.5)


def gallery(Z, Y, side, snow=False):
    """The iron galleries: posts, railings and the floor edge, in one upright plane along the curb."""
    a = np.zeros(Z.shape, bool)
    al = np.broadcast_to(C("#23272b"), Z.shape + (3,)).copy()
    for z0, z1, wc, sc, top, gal, brick in (LEFT if side < 0 else RIGHT):
        if not gal:
            continue
        m = (Z >= z0 + 0.05) & (Z < z1 - 0.05)
        n = max(2, round((z1 - z0) / 2.5))
        u = (Z - z0) / (z1 - z0) * n
        s = u % 1
        bw = (z1 - z0) / n
        d = np.minimum(s, 1 - s) * bw
        post = (d < 0.055) & (Y > 0) & (Y < YG + 3.0)
        base = (d < 0.11) & (Y < 0.45) & (Y > 0)
        rail = (np.abs(Y - YG - 1.02) < 0.05) | (np.abs(Y - YG - 0.13) < 0.035) | (np.abs(Y - YG - 0.84) < 0.025)
        q = (Z / 0.34) % 1 - 0.5
        yy = (Y - YG - 0.48) / 0.34
        lace = (np.abs(np.hypot(q, yy) - 0.40) < 0.10) | (np.abs(q) > 0.44)
        lace &= (Y > YG + 0.13) & (Y < YG + 0.86)
        slab = (Y > YG - 0.16) & (Y < YG + 0.08)

        # cast iron brackets hanging under the slab and under the gallery roof
        def ironwork(yt):
            dep = 0.24 + 0.62 * np.exp(-d / 0.32)
            t = yt - Y
            r = np.abs(np.hypot(((Z / 0.24) % 1 - 0.5) * 0.24, ((t / 0.24) % 1 - 0.5) * 0.24) - 0.085) < 0.04
            return (t > 0) & (t < dep) & (r | (np.abs(t - dep) < 0.045))

        rf = (Y > YG + 2.95) & (Y < YG + 3.2)
        x = m & (post | base | rail | lace | slab | ironwork(YG - 0.16) | ironwork(YG + 2.95) | rf)
        a |= x
        al[m & slab] = C("#6b6558")
        al[m & rf] = C("#5c5a56")
        if snow:
            al[m & ((rf & (Y > YG + 3.0)) | (slab & (Y > YG - 0.04)) | (rail & (np.abs(Y - YG - 1.04) < 0.07)))] = SNOW
    return al, a


def ferns(Z, Y, side, snow=False):
    """Hanging baskets between the posts and flower boxes on the railing."""
    a = np.zeros(Z.shape, bool)
    al = np.zeros(Z.shape + (3,))
    for z0, z1, wc, sc, top, gal, brick in (LEFT if side < 0 else RIGHT):
        if not gal:
            continue
        n = max(2, round((z1 - z0) / 2.5))
        bw = (z1 - z0) / n
        for i in range(n):
            zc, yc = z0 + (i + 0.5) * bw, 2.86
            near = np.flatnonzero((np.abs(Z - zc) < 0.8) & (Y > 2) & (Y < YG + 1.4))
            z, y = Z[near], Y[near]
            r = np.hypot((z - zc) / 0.52, (y - yc) / np.where(y < yc, 0.62, 0.34))
            ragged = 0.72 + 0.45 * vnoise(np.arctan2(y - yc, z - zc) * 7 + zc * 3, z * 0 + zc)
            leaf = (r < ragged) | ((np.abs(z - zc) < 0.02) & (y > yc) & (y < YG))
            light = 0.55 + 0.75 * fbm(z * 9, y * 9, 2) - 0.25 * (y < yc - 0.1)
            color = C("#4f8a3c") * light[:, None]
            if snow:
                color[y > yc - 0.05 + 0.3 * (light - 0.8)] = SNOW * 0.95
            elif (i + int(z0)) % 2 == 0:  # flower boxes along the rail
                box = (np.abs(z - zc) < 0.75) & (np.abs(y - YG - 0.98) < 0.16 + 0.14 * vnoise(z * 9, z * 0 + z0))
                f = cell(z * 9, y * 9)[:, None]
                color[box] = np.where(f > 0.62, C("#d8506a"), C("#467a38") * (0.6 + f))[box]
                leaf |= box
            a[near[leaf]] = True
            al[near[leaf]] = color[leaf]
    return al, a


def cathedral_layer(L, w, h, k, mir=False):
    """Back of the cathedral seen down the street: painted flat, k = supersample."""
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    em = Image.new("L", im.size, 0)
    e = ImageDraw.Draw(em)
    X = lambda x: (CX + x) * k
    Yy = lambda y: y * k

    def r(x0, y0, x1, y1, c):
        d.rectangle([X(x0), Yy(y0), X(x1) - 1, Yy(y1) - 1], fill=c)

    def p(pts, c):
        d.polygon([(X(x), Yy(y)) for x, y in pts], fill=c)

    st, hi, sh, dk, sl, sls, sg = "#d8cbb0", "#efe4cb", "#a3967e", "#4a4238", "#5b6070", "#444858", "#7a8094"
    if L.kind == "snow":
        sl, sls, sg = "#dfe6f0", "#aab4c8", "#f4f7fc"
    # nave
    r(-25, 64, 25, 100, st)
    r(18, 64, 25, 100, sh)
    p([(-27, 64), (0, 48), (27, 64)], sl)
    p([(0, 48), (27, 64), (8, 64)], sls)
    r(-27, 64, 27, 66, sh)

    def tower(cx, hw, top, base, sp):
        r(cx - hw, top, cx + hw, base, st)
        r(cx - hw, top, cx - hw + 2, base, hi)
        r(cx + hw - 3, top, cx + hw, base, sh)
        r(cx - hw - 1, top - 2, cx + hw + 1, top, hi)
        r(cx - hw - 1, top, cx + hw + 1, top + 1, sh)
        p([(cx - hw, top - 2), (cx, sp), (cx + hw, top - 2)], sl)
        p([(cx, sp), (cx + hw, top - 2), (cx + 1, top - 2)], sls)
        p([(cx - hw, top - 2), (cx, sp), (cx - hw + 2.4, top - 2)], sg)
        r(cx - 0.4, sp - 5, cx + 0.6, sp + 1, dk)
        r(cx - 1.6, sp - 3.4, cx + 1.8, sp - 2.5, dk)

    tower(-19, 6, 48, 82, 27)
    tower(19, 6, 48, 82, 27)
    tower(0, 8, 38, 80, 9)
    for cx in (-19, 19):
        r(cx - 2, 53, cx + 2, 61, dk)
        d.ellipse([X(cx - 2), Yy(51), X(cx + 2), Yy(55)], fill=dk)
        r(cx - 6, 66, cx + 6, 67, sh)
    d.ellipse([X(-4.4), Yy(41.6), X(4.4), Yy(50.4)], fill="#8a7f6a")
    d.ellipse([X(-3.6), Yy(42.4), X(3.6), Yy(49.6)], fill="#f6f0dc" if not mir else "#8a7f6a")
    d.line([X(0), Yy(46), X(0), Yy(43.4)], fill=dk, width=k)
    d.line([X(0), Yy(46), X(2.2), Yy(47)], fill=dk, width=k)
    r(-2.5, 55, 2.5, 64, dk)
    d.ellipse([X(-2.5), Yy(52.5), X(2.5), Yy(57.5)], fill=dk)
    for x in (-11, -4, 4, 11):
        r(x - 1.6, 71, x + 1.6, 79, dk)
        e.rectangle([X(x - 1), Yy(72), X(x + 1) - 1, Yy(79) - 1], fill=235)
    for cx in (-19, 19):
        e.rectangle([X(cx - 1), Yy(54), X(cx + 1) - 1, Yy(60)], fill=90)
    e.ellipse([X(-3.6), Yy(42.4), X(3.6), Yy(49.6)], fill=150)
    a = np.asarray(im, float) / 255.0
    return a[..., :3], a[..., 3], np.asarray(em, float) / 255.0


def render(cond, extra=()):
    """Returns the light, the picture, its mirror image in the street (or None), how far away each ground pixel is,
    which pixels are ground, and which are open sky. extra: more lamps, like the robot's crystal ball."""
    L = Light(cond)
    L.lamps = list(extra)
    keep = {}
    k = SS
    h, w = H * k, W * k
    if L.night or L.kind in ("rain", "fog"):
        p = 1 if L.night else 0.22
        for x, y, z in LAMPS:
            L.lamps.append(((x, y, z), WARM * (2.3 if L.night else 0.8) * p, 2.0))
        if L.night:
            for z in (9, 16, 23, 33, 43):
                L.lamps.append(((-5.4, 1.6, z), WARM * 0.55, 1.6))
                L.lamps.append(((5.4, 1.6, z + 2), WARM * 0.55, 1.6))
    if not L.night and L.kind in ("clear", "partly"):  # sunlit right side bounces warm light on to the shaded left
        for z in (9, 17, 27, 40):
            L.lamps.append(((2.5, 1.8, z), C([0.46, 0.36, 0.24]) * 1.15, 4.5))
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    px = (xs + np.float32(0.5)) / k
    py = (ys + np.float32(0.5)) / k
    dx = (px - CX) / F
    dy = -(py - HY) / F

    def view(dx, dy, mirror=False):
        """The street, or with mirror=True what a wet street would show of it."""
        # sky
        t = np.clip(py / HY, 0, 1.2) if not mirror else np.clip((2 * HY - py) / HY, 0, 1.2)
        col = sky(L, px, t * HY, cond)
        # trees behind and around the cathedral, cathedral
        ypos = py if not mirror else 2 * HY - py + 2
        if not mirror:
            ca, aa, ee = cathedral_layer(L, W, H, k)
        else:
            ca, aa, ee = cathedral_layer(L, W, H, k, True)
            src = np.clip((2 * HY + 3 - py) * k, 0, h - 1).astype(int)[:, 0]
            ca, aa, ee = ca[src], aa[src], ee[src] * 0.25
        P = ((px - CX) * 0.26, EYE + (HY - ypos) * 0.26, np.full(px.shape, 70.0))
        n = (-0.5, 0.3, -0.8)
        s = L.shade(ca, P, n)
        if L.night:
            s = ca * (L.amb * 1.25 + C([0.62, 0.46, 0.26]) * (sm(40, 88, ypos) * 0.95 + 0.10)[..., None])
        else:
            s = s * 1.02
        s = s + ee[..., None] * C([1, 0.70, 0.30]) * (1 if L.night else 0.0 if L.kind != "rain" else 0.35)
        s = L.fog(s, np.full(px.shape, 58.0))
        col = over(col, s, aa)
        g = ypos - (76 + 7 * fbm(px * 0.16, px * 0 + 3, 3) * 1.0)
        m = (g > 0) & (ypos < 96)
        tc = C("#35552f" if L.kind != "snow" else "#a9b8b4") * (0.45 + 0.9 * fbm(px * 0.5, ypos * 0.5, 3))[..., None]
        s = L.fog(tc * (L.amb * 1.4 + L.dir * 0.5 + (C([0.25, 0.16, 0.07]) if L.night else 0)), np.full(px.shape, 55.0))
        col = np.where(m[..., None], s, col)
        # each plane only works on the pixels it covers
        if not mirror:
            cov = (aa > 0) | m

        def put(m, al, a, P, n, sv=1.0, mul=None, em=None, Z=None):
            s = L.shade(al, P, n, sv)
            if mul is not None:
                s = s * mul[..., None]
            if em is not None:
                s = s + em
            s = L.fog(s, Z)
            col[m] = np.where(a[..., None] > 0, s, col[m])
            if not mirror:
                cov[m] |= a > 0

        for side in (-1, 1):
            v = side * dx
            Zw = np.where(v > 1e-4, XW / np.maximum(v, 1e-4), 1e9)
            Yw = EYE + dy * Zw
            Yw = np.abs(Yw) if mirror else Yw
            m = (Zw < 62) & (Zw > 3) & (Yw >= 0) & (Yw < 11)
            Z, Y = Zw[m], Yw[m]
            al, em, a = wall(Z, Y, side, L)
            sv = np.where((Y < YG) & (Y > YG - 2.6) & _has_gallery(Z, side), 0.12, 1.0) * (np.where(Z > 14, 0.8, 1))
            put(
                m,
                al,
                a,
                (np.full(Z.shape, side * XW), Y, Z),
                (-side, 0, 0),
                sv,
                _shade(Y, Z, side, L),
                em * (1 if L.night else (0.45 if L.kind in ("rain", "fog", "cloudy") else 0.10)),
                Z,
            )
        if not mirror:
            Zg = np.where(dy < -1e-4, EYE / np.maximum(-dy, 1e-4), 1e9)
            Xg = dx * Zg
            m = (Zg < 62) & (np.abs(Xg) < XW + 0.02)
            X, Z = Xg[m], Zg[m]
            sv = np.where(X < -1.2, 0.0, 1.0) if not L.night else 0.5
            put(
                m,
                ground(X, Z, L.kind == "snow"),
                np.ones(X.shape),
                (X, np.zeros_like(X), Z),
                (0, 1, 0),
                sv,
                np.where(np.abs(X) > XG, 0.72, 1.0),
                None,
                Z,
            )
            keep.update(ground=m, far=Zg)
        for side in (-1, 1):
            v = side * dx
            d = dy if not mirror else -dy
            Zs = np.where(d > 1e-4, (YG - EYE if not mirror else YG + EYE) / np.maximum(d, 1e-4), 1e9)
            Xs = dx * Zs
            m = (side * Xs > XG) & (side * Xs < XW) & (Zs < 62)
            m[m] = _has_gallery(Zs[m], side)
            Z = Zs[m]
            X = Xs[m]
            put(
                m,
                C("#8a7c66") * (0.55 + 0.45 * ((Z / 0.5) % 1 > 0.15))[..., None],
                np.ones(Z.shape),
                (X, np.full_like(X, YG), Z),
                (0, -1, 0),
                Z=Z,
            )
            Z2 = np.where(v > 1e-4, XG / np.maximum(v, 1e-4), 1e9)
            Y2 = EYE + dy * Z2
            Y2 = np.abs(Y2) if mirror else Y2
            m = (Z2 < 62) & (Y2 >= 0) & (Y2 < YG + 3.3)
            Z, Y = Z2[m], Y2[m]
            for fn in (gallery, ferns):
                al, a = fn(Z, Y, side, L.kind == "snow")
                put(m, al, a, (np.full_like(Y, side * XG), Y, Z), (-side * 0.7, 0.3, -0.6), Z=Z)
        if not mirror:
            keep["drawn"] = cov
        return col

    col = view(dx, dy)
    refl = down(view(dx, dy, True)) if L.wet or L.night else None
    return L, down(col), refl, down(keep["far"]), down(keep["ground"].astype(float)) > 0.5, down(keep["drawn"].astype(float)) == 0


def _has_gallery(Z, side):
    m = np.zeros(Z.shape, bool)
    for (z0, z1, *r) in (LEFT if side < 0 else RIGHT):
        if r[3]:
            m |= (Z >= z0) & (Z < z1)
    return m


def _shade(Y, Z, side, L):
    g = _has_gallery(Z, side)
    a = np.where(g & (Y < YG), 0.55 + 0.45 * sm(0, 1.7, YG - Y), 1.0)
    return a * (0.75 + 0.25 * sm(0, 0.8, Y))


def ground(X, Z, snow=False):
    """Flagstones, curbs and brick sidewalks."""
    n = fbm(X * 1.2, Z * 0.9, 4)
    f = fbm(X * 6, Z * 4, 2)
    al = C("#77757c") * (0.68 + 0.55 * n + 0.12 * f)[..., None]
    # big worn flagstones in the roadway
    row = np.floor(Z / 1.25)
    j = ((Z / 1.25) % 1 < 0.07) | (((X / 1.7 + row * 0.5) % 1) < 0.045)
    st = 0.86 + 0.26 * cell(X / 1.7 + row * 0.5, row)
    al *= st[..., None]
    al = np.where(j[..., None], al * 0.5, al)
    wk = np.abs(X) > XG - 0.55
    r2 = np.floor(Z / 0.8)
    b = ((Z / 0.8) % 1 < 0.10) | (((X / 0.8 + r2 * 0.5) % 1) < 0.08)
    bc = C("#9a7768") * (0.7 + 0.4 * n + 0.25 * cell(X / 0.8 + r2 * 0.5, r2))[..., None]
    bc = np.where(b[..., None], bc * 0.62, bc)
    al = np.where(wk[..., None], bc, al)
    cb = np.abs(np.abs(X) - (XG - 0.62)) < 0.10
    al = np.where(cb[..., None], C("#b9b4a8") * (0.8 + 0.3 * n)[..., None], al)
    al = np.where((np.abs(np.abs(X) - (XG - 0.80)) < 0.09)[..., None], al * 0.4, al)
    al = np.where((np.abs(X) < 0.16)[..., None], al * 0.62, al)
    if snow:  # thin in the two wheel tracks, thick everywhere else
        track = np.exp(-(((np.abs(X - 0.2) - 1.0) / 0.32) ** 2))
        al = lerp(
            al,
            SNOW * (0.80 + 0.24 * n + 0.06 * f)[..., None],
            np.clip(sm(0.26, 0.48, n + 0.12 * f) * 0.95 - track * 0.55, 0, 1)[..., None],
        )
    return al


def sky(L, x, y, cond):
    """A gradient for the hour, with clouds as thick as the forecast says."""
    t = np.clip(y / HY, 0, 1.1)
    k = L.kind
    if L.night:
        ramp = (
            [(0, "#0a0e2c"), (0.35, "#141b48"), (0.65, "#2a2a66"), (0.85, "#4e3a74"), (1.1, "#7d5278")]
            if k in ("clear", "partly")
            else [(0, "#15182c"), (0.5, "#24263f"), (1.1, "#4c4258")]
        )
    else:
        ramp = (
            [(0, "#4c84c4"), (0.4, "#86b2d4"), (0.75, "#d0d8cc"), (1.1, "#f6dc9c")]
            if cond.get("hot") and k in ("clear", "partly")
            else (
                [(0, "#2f6cc0"), (0.4, "#5b98d8"), (0.75, "#a4cbe4"), (1.1, "#f0dcb4")]
                if k in ("clear", "partly")
                else [(0, "#66707e"), (0.5, "#8b949c"), (1.1, "#b4b8b6")]
            )
        )
    out = np.zeros(x.shape + (3,))
    out[:] = C(ramp[0][1])
    for (a, c0), (b, c1) in zip(ramp, ramp[1:]):
        m = t >= a
        out[m] = lerp(C(c0), C(c1), np.clip((t - a) / (b - a), 0, 1)[..., None])[m]
    amt = {
        "clear": 0.60 if not L.night else 0.72,
        "partly": 0.47,
        "cloudy": 0.30,
        "rain": 0.26,
        "snow": 0.28,
        "fog": 0.33,
        "haze": 0.40,
    }[k]
    n = fbm(x * 0.022 + 4, y * 0.062 + 2, 5)
    n2 = fbm(x * 0.022 + 4.12, y * 0.062 + 1.8, 5)
    a = sm(amt, amt + 0.17, n)
    lit = np.clip(0.55 + (n - n2) * 5, 0, 1)
    if L.night:
        cl = (
            lerp(C("#23264e"), C("#6a6590"), lit[..., None])
            if k in ("clear", "partly")
            else lerp(C("#1b1d30"), C("#4a4a64"), lit[..., None])
        )
    else:
        cl = (
            lerp(C("#a9b9d2"), C("#fdf8ea"), lit[..., None])
            if k in ("clear", "partly")
            else lerp(C("#59616c"), C("#a9b0b4"), lit[..., None])
        )
    return over(out, cl, a * (0.9 if k != "clear" else 0.7))
