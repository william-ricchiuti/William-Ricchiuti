"""The profile header: one screen of a point-and-click adventure game that never existed.

A robot fortune teller gives the forecast on a French Quarter street, above a panel of verbs and an inventory of
William's own projects. street.py paints the street in the light of the hour, sprites.py holds the hand-drawn parts,
and this file puts them together and moves them. Everything repeats within the loop, so the GIF has no seam.
"""
import math, random

import numpy as np
from PIL import Image

import painter, street
from font import BIG, SMALL, draw_text, text_width
from painter import B4, C, Palette, SCALE, W, fbm, lerp, sm, tone, vnoise
from sprites import BALL, CURSOR, HERO, HERO_BLINK, ICONS, LAN, P0, ROBOT, ROBOT_B, ROBOT_O, TABLE, UMB

SH = street.H                          # rows of street; the panel is below
H = SH + 60
FRAMES, FRAME_MS = 160, 100
NAME, TAGLINE = "William Ricchiuti", "Making AI make sense"
SKY_XY = (258, 17)                     # the sun or the moon
ROBOT_XY, HERO_XY, SPEECH_XY = (70, 146), (168, 151), (96, 65)       # bottom left, bottom left, middle of the top line
MAX_SPEECH_PX = 154                    # what the robot says stays between the edge of the picture and the cathedral
VERBS = ["Look at", "Talk to", "Pick up", "Use", "Build", "Explain"]
# From this frame on: the verb, what it is used on, which inventory slot lights up, and where the pointer goes.
SCRIPT = [(0, "Talk to", "robot about weather", None, (133, 116)), (36, "Look at", "St. Louis Cathedral", None, (226, 58)),
          (72, "Pick up", "beignet", 9, (369, 204)), (104, "Use", "Foxwright", 0, (284, 184)),
          (134, "Talk to", "robot about weather", None, (133, 116))]
TALKING = lambda t: t < 26 or t >= 140
FAIR = ("clear", "partly")
SNOW, SNOW_FAR = "#fcfcfc", "#b8c0d4"


class Film:
    """The finished frames as palette numbers, with the one palette they share."""
    def __init__(self, frames, palette): self.frames, self.palette = frames, palette
    def rgb(self, i): return np.array(list(self.palette), "uint8").reshape(-1, 3)[self.frames[i]]
    def save(self, out): painter.save_gif(self.frames, self.palette, out, FRAME_MS)


# ---------------------------------------------------------------- light and sky
def halo(img, x, y, r, color, strength):
    ys, xs = np.mgrid[:img.shape[0], :img.shape[1]]
    img += (np.exp(-(np.hypot(xs - x, ys - y) / r) ** 2 * 2.2) * strength)[..., None] * C(color)


def moon(img, phase):
    """Real lunar phase. phase: 0 new .. .5 full .. 1 new. Lit side per northern hemisphere."""
    (cx, cy), r = SKY_XY, 6.3
    ys, xs = np.mgrid[:img.shape[0], :img.shape[1]]
    u, v = (xs - cx) / r, (ys - cy) / r
    edge = math.cos(2 * math.pi * phase) * np.sqrt(np.maximum(0, 1 - v * v))
    disc, lit = u * u + v * v <= 1, (u > edge) if phase < .5 else (u < -edge)
    halo(img, cx, cy, 26, "#8088c0", .30 * (1 - abs(phase - .5) * 1.9))
    img[disc & ~lit] = img[disc & ~lit] * .8 + C("#2c3058") * .2                # the dark side barely shows
    img[disc & lit] = (C("#f6f0d4") * (.86 + .22 * fbm(xs * .45, ys * .45, 2))[..., None])[disc & lit]


def backdrops(cond):
    """The street in floating point colors, once, or four times with moving reflections when it is wet."""
    night, fair = cond["tod"] == "night", cond["sky"] in FAIR
    glow = [((-3.0, 1.35, 10.0), C([.25, .75, 1.0]) * .9, 1.1)] if night else []
    light, img, mirror, far, ground, sky = street.render(cond, glow)
    yy, xx = np.mgrid[:SH, :W]
    shots = []
    for phase in range(4 if light.wet else 1):
        q = img.copy()
        if light.wet:
            near = np.clip((yy - street.HY) / 70, 0, 1)
            shift = np.sin(yy * (1.9 - .9 * near) + phase * math.pi / 2) * (.4 + 1.6 * near) + (vnoise(xx * .09, yy * .5 + phase * 7) - .5) * 3 * near
            ripple = mirror[yy, np.clip(xx + np.round(shift).astype(int), 0, W - 1)]
            wet = lerp(q * .62, ripple * 1.15, (.62 * np.clip(1 - far / 80, .35, 1))[..., None])
            q = np.where(ground[..., None], lerp(q, wet, np.exp(-far * light.fogd * 1.6)[..., None]), q)     # fades into the fog
        elif mirror is not None and cond["sky"] != "snow":
            q = np.where(ground[..., None], lerp(q, mirror, .13), q)          # a little polish on dry stone at night
        for x, y, z in street.LAMPS:
            if night or light.wet: halo(q, *project(x, y, z, 4), 230 / z, "#ffb050", .50 if night else .2)
        if fair:
            z = q.copy()
            if night: moon(z, cond.get("moon", .3))
            else: halo(z, *SKY_XY, 26, "#fff0b8", .5)
            q = np.where(sky[..., None], z, q)
        if night: halo(q, 212, 46, 46, "#7a6a90", .10)                        # floodlight on the cathedral
        x, y = SPEECH_XY
        q = q * (1 - .52 * np.exp(-(np.abs((xx - x) / 64.) ** 4 + np.abs((yy - y - 12) / 17.) ** 4)))[..., None]   # darker behind the words
        q = tone(q, 1.28, 1.24 if night else 1.10)
        if fair and not night: q[sky & (np.hypot(xx - SKY_XY[0], yy - SKY_XY[1]) < 7)] = C("#fffbe0")
        shots.append(q)
    return shots, ground, sky


def project(x, y, z, down=0):
    return street.CX + street.F * x / z, street.HY - street.F * (y - street.EYE) / z + down


def stars(sky):
    rnd, out = random.Random(5), []
    for _ in range(70):
        x, y, ph = rnd.randint(150, 300), rnd.randint(2, 70), rnd.randint(0, 9)
        if sky[y - 1:y + 2, x - 1:x + 2].all() and math.hypot(x - SKY_XY[0], y - SKY_XY[1]) > 11: out.append((x, y, ph))
    return out


# ---------------------------------------------------------------- sprites and panel
def blit(a, rows, x, y, pal, tint=None, recolor=None):
    """Draw a sprite. tint(color) puts it in the light of the scene, except for the letters that glow by themselves."""
    colors = {}
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "." or not (0 <= y + j < a.shape[0] and 0 <= x + i < a.shape[1]): continue
            if ch not in colors:
                col = C((recolor or {}).get(ch, P0[ch]))
                colors[ch] = pal.add(col if tint is None or ch in "xRlg" else tint(col))
            a[y + j, x + i] = colors[ch]


def button(a, c, x, y, w, h, face, light, dark):
    a[y:y + h, x:x + w] = c("#20123a"); a[y + 1:y + h - 1, x + 1:x + w - 1] = c(light)
    a[y + 2:y + h - 1, x + 2:x + w - 1] = c(dark); a[y + 2:y + h - 2, x + 2:x + w - 2] = c(face)


def panel(pal, verb, thing, slot):
    """The sentence line, the verbs, the brass name plate and the inventory."""
    a, c = np.zeros((H - SH, W), np.uint8), pal.add
    a[:13] = c("#0c0814"); a[13:] = c("#3c2458"); a[13] = c("#6c4494"); a[-1] = c("#20123a")
    ys, xs = np.mgrid[14:H - SH - 1, :W]
    grain = fbm(xs * .13, (ys + SH) * .33, 3) + np.tile(B4, (20, W // 4))[:ys.shape[0]] * .5
    a[14:-1] = np.where(grain > .72, c("#46296a"), np.where(grain < .3, c("#341e4e"), a[14:-1]))
    say = f"{verb} {thing}"
    draw_text(a, (W - text_width(say, SMALL)) // 2, 4, say, c("#f0c850"))
    for i, v in enumerate(VERBS):
        x, y, on = 4 + i % 2 * 52, 15 + i // 2 * 14, v == verb
        button(a, c, x, y, 50, 13, *(("#2f8a50", "#7ce098", "#1c5a34") if on else ("#58347e", "#8c60b8", "#3c2458")))
        draw_text(a, x + 25 - text_width(v, SMALL) // 2, y + 3, v, c("#ffffff" if on else "#f0c850"))
    x0, x1 = 112, 262
    button(a, c, x0, 16, x1 - x0, 41, "#a87c28", "#a87c28", "#f0c850"); a[19:54, x0 + 3:x1 - 3] = c("#241440")
    draw_text(a, (x0 + x1 - text_width(NAME)) // 2, 23, NAME, c("#ffe9a8"), BIG, c("#0c0814"))
    draw_text(a, (x0 + x1 - text_width(TAGLINE, SMALL)) // 2, 39, TAGLINE, c("#8ce0a8"))
    for i, icon in enumerate(ICONS.values()):
        x, y, on = 268 + i % 5 * 23, 15 + i // 5 * 21, i == slot
        button(a, c, x, y, 22, 20, *(("#3a2a5c", "#f0c850", "#a87c28") if on else ("#180c28", "#8c60b8", "#58347e")))
        blit(a, icon, x + 5, y + 10 - len(icon) // 2, pal)
    return a


def pointer(t):
    """What the player is doing at frame t: the line of the script, and where the pointer is."""
    i = max(i for i, line in enumerate(SCRIPT) if line[0] <= t)
    after = SCRIPT[(i + 1) % len(SCRIPT)]; end = after[0] or FRAMES
    u = float(sm(end - 12, end - 1, t))
    return SCRIPT[i], round(lerp(SCRIPT[i][4][0], after[4][0], u)), round(lerp(SCRIPT[i][4][1], after[4][1], u))


# ---------------------------------------------------------------- falling weather
def falling(n, seed, kinds):
    """Drops or flakes. Each falls a whole number of times per loop, one pixel row at a time or faster."""
    rnd = random.Random(seed)
    return [(rnd.randint(0, W + 40), rnd.randrange(FRAMES), rnd.choice(kinds)) for _ in range(n)]


def rain(a, t, drops, colors):
    for x0, y0, (speed, length, tone_) in drops:
        fallen = y0 + t * speed; y = fallen % FRAMES - 2; x = (x0 + fallen // FRAMES % speed * 37 - y // 4) % (W + 40) - 20
        for q in range(length):
            if 0 <= x - q // 4 < W and 0 <= y + q < SH: a[y + q, x - q // 4] = colors[tone_]


def splashes(a, t, ground, colors):
    rnd = random.Random(t // 2 % (FRAMES // 2))
    for _ in range(24):
        x, y = rnd.randint(30, W - 30), rnd.randint(100, SH - 2)
        if ground[y, x]: a[y, x], a[y, x + 1] = colors[0], colors[1]


def snowfall(a, t, flakes, colors):
    for x0, y0, (speed, size) in flakes:
        fallen = y0 + t * speed; y = fallen % FRAMES - 2
        x = round(x0 + fallen // FRAMES % speed * 37 + 3 * math.sin(2 * math.pi * (t % FRAMES / FRAMES * 2 + x0 / 60))) % W
        if 0 <= y < SH - 1:
            a[y, x] = colors[size > 1]
            if size > 1: a[y, (x + 1) % W] = colors[1]
            if size > 2: a[y + 1, x] = a[y + 1, (x + 1) % W] = colors[1]


# ---------------------------------------------------------------- the picture
def render(cond, message, frames=FRAMES):
    """cond: tod 'day'|'night', sky 'clear'|'partly'|'cloudy'|'rain'|'snow'|'fog'|'haze', moon 0..1, hot bool.
    message: what the robot says, in one or two lines."""
    night, kind = cond["tod"] == "night", cond["sky"]
    shots, ground, sky = backdrops(cond)
    pal = Palette(shots[:2], 168); c = pal.add
    street_ = [pal.fit(q, .022 if night else .028) for q in shots]
    if night: tint = lambda col: col * C([.80, .72, .76]) + C([.05, .035, .0])
    else: tint = lambda col: col if kind in FAIR else col * .88
    warm = (lambda col: col * C([.80, .70, .66])) if night else None
    shadow, ink, words = c("#0c0a14"), c("#08060e"), c("#b4fff2")
    twinkle = [c(v) for v in ("#f4f0d8", "#f4f0d8", "#c8c8e0", "#8c8cb8", "#c8c8e0", "#f4f0d8", "#f4f0d8", "#f4f0d8", "#b0b0d0", "#f4f0d8")]
    ray = c("#6c6ca0")
    sparks = stars(sky) if night and kind in FAIR else []
    wet = [c(v) for v in (("#a8b8dc", "#6c7ca8", "#505c88") if night else ("#e4ecf4", "#b8c4d0", "#98a4b0"))]
    drops = falling(130, 4, [(13, 7, 0), (13, 7, 0), (9, 5, 1), (6, 3, 2)]) if kind == "rain" else []
    flakes = falling(190, 13, [(1, 1), (1, 1), (2, 2), (2, 2), (3, 3)]) if kind == "snow" else []
    snow = [c(SNOW_FAR), c(SNOW)]
    (rx, ry), (hx, hy), (tx, ty) = ROBOT_XY, HERO_XY, SPEECH_XY
    panels, out = {}, []
    for t in range(frames):
        a = np.zeros((H, W), np.uint8); s = a[:SH]
        s[:] = street_[t // 4 % len(street_)]
        for x, y, ph in sparks:
            s[y, x] = twinkle[(t // 8 + ph) % 10]
            if ph == 0: s[y, x + 1] = s[y, x - 1] = s[y + 1, x] = s[y - 1, x] = ray
        x, y = project(*street.LAMPS[1]); flicker = t // 4 % 20 == 3             # the nearest gas lamp
        blit(s, LAN, int(x) - 3, int(y) - 6, pal, None, {"o": "#141018", "g": "#ffc860", "G": "#e89038", "l": "#ffc860" if flicker else "#fff8d8"}
             if night else {"o": "#141018", "g": "#c8d0c8", "G": "#98a49c", "l": "#f0f4f0"})
        for x0, x1, y in ((rx - 1, rx + 54, ry), (hx - 2, hx + 17, hy)):       # shadows on the ground
            for y_, x_ in ((y_, x_) for y_ in range(y - 1, y + 3) for x_ in range(x0, x1)):
                if (x_ + y_) % 2 == 0 or y_ == y: s[y_, x_] = shadow
        face = ROBOT_B if t % 40 in (20, 21) else ROBOT_O if TALKING(t) and t // 2 % 2 else ROBOT
        blit(s, face, rx + 15, ry - 42 + t // 8 % 2, pal, warm); blit(s, TABLE, rx, ry - 18, pal, tint)
        pulse = t // 4 % 4
        blit(s, BALL, rx + 19, ry - 29, pal, None, {"i": ("#3c98e0", "#48a8ec", "#58b8f8", "#48a8ec")[pulse],
                                                    "I": ("#98d8fc", "#a8e4ff", "#c0f0ff", "#a8e4ff")[pulse]})
        blit(s, HERO_BLINK if t % 80 in (50, 51) else HERO, hx, hy - len(HERO), pal, tint)
        if kind in ("rain", "snow"):
            top = hy - len(HERO); s[top - 6:top + 27, hx + 2] = c("#a88858")
            blit(s, UMB, hx - 12, top - 14, pal, tint, {"r": "#b03038", "R": "#e05a50"}); blit(s, ["sss", "SsS"], hx + 1, top + 24, pal, tint)
            if kind == "snow":
                for i in range(7, 22): s[top - 14 + (1 if 11 <= i <= 17 else 2), hx - 12 + i] = snow[1]
        if drops: rain(s, t, drops, wet); splashes(s, t, ground, wet)
        if flakes: snowfall(s, t, flakes, snow)
        for i, line in enumerate(message): draw_text(s, tx - text_width(line) // 2, ty + i * 13, line, words, BIG, ink)
        (_, verb, thing, slot, _), x, y = pointer(t)
        if (verb, slot) not in panels: panels[verb, slot] = panel(pal, verb, thing, slot)
        a[SH:] = panels[verb, slot]
        blit(a, CURSOR, x, y, pal)
        out.append(a)
    return Film(out, pal.bytes())
