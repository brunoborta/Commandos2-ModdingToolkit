"""Draw the HD menu screens and write them in the layout ModernPatch reads.

The random generators have fixed seeds, so the same background always gives the
same pixels. Changing the order of the draws changes the output.
"""

import os
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).parent / "fonts" / "StardosStencil-Bold.ttf"
SCREENS = ("options", "sound", "game")
W, H = 1920, 1080
SS = 4  # supersampling of the lettering
CX = 960
ROWS = [("CONFIGURE CONTROLS", 502), ("SOUND OPTIONS", 586), ("GAME OPTIONS", 670)]

rng = bg = paper = None


def save(path, image):
    # cv2.imwrite cannot open non-ASCII Windows paths.
    ok, data = cv2.imencode(Path(path).suffix, image)
    if not ok:
        raise OSError(f"Could not encode {path}")
    Path(path).write_bytes(data.tobytes())


def set_background(general, swinir):
    """Blend the two 4x predictions, reduce to 1920x1080 and add paper grain"""
    global rng, bg, paper
    rng = np.random.default_rng(7)
    a, b = general.astype(np.float32), swinir.astype(np.float32)
    bg = cv2.resize(a * 0.6 + b * 0.4, (1922, 1080), interpolation=cv2.INTER_AREA)[:, 1:1921]
    bg += cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), 0.7)[..., None] * 3.2
    bg = bg + (bg - cv2.GaussianBlur(bg, (0, 0), 1.4)) * 0.35
    paper = bg.copy()


def noise(h, w, s):
    n = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), s)
    return n / n.std()


def lettering(text, cap, track, rough=1.0):
    f = ImageFont.truetype(str(FONT), int(cap * SS / 0.70), layout_engine=ImageFont.Layout.BASIC)
    ws = [f.getlength(c) * 1.06 + track * SS for c in text]
    w = int(sum(ws) - track * SS) + 16 * SS
    h = int(cap * 2 * SS)
    im = Image.new("L", (w, h))
    d = ImageDraw.Draw(im)
    x = 8 * SS
    base = int(cap * 1.5 * SS)
    for c, q in zip(text, ws):
        d.text((x, base), c, font=f, fill=255, anchor="ls")
        x += q
    m = np.asarray(im, np.float32) / 255
    w = int(w * 1.13) // SS * SS
    h = h // SS * SS
    m = cv2.resize(m, (w, h))
    # worn, slightly eaten edges like the original stamp lettering
    m = (
        cv2.GaussianBlur(m, (0, 0), (0.8 if cap > 34 else 0.45) * SS)
        + noise(h, w, 1.0 * SS) * 0.055 * rough
        + noise(h, w, 3 * SS) * 0.03 * rough
    )
    m = np.clip((m - 0.52) * 6 + 0.5, 0, 1)
    return cv2.resize(m, (w // SS, h // SS), interpolation=cv2.INTER_AREA), cap


def over(img, m, x, y, col, al=1.0):
    h, w = m.shape
    r = img[y : y + h, x : x + w]
    k = (m * al)[..., None]
    r[:] = r * (1 - k) + np.asarray(col, np.float32) * k


def write(img, text, cx, cy, cap, track, rgb, shadow=1.0, dark=False):
    m, _ = lettering(text, cap, track, 1.0 if cap > 34 else 0.75)
    h, w = m.shape
    x = int(cx - w / 2)
    y = int(cy - cap)  # cap centre on cy
    if not dark:
        p = int(cap * 0.5) + 8
        big = np.pad(m, p)
        o = max(2, round(cap * 0.085))
        over(
            img,
            np.clip(cv2.GaussianBlur(big, (0, 0), cap * 0.11) * 1.25, 0, 1),
            x - p + o,
            y - p + o,
            (8, 12, 14),
            0.85 * shadow,
        )
        over(img, m, x + o // 2 + 1, y + o // 2 + 1, (10, 15, 18), 0.8)
    t = np.asarray(rgb[::-1], np.float32) * np.ones((h, w, 1), np.float32)
    tex = paper[y : y + h, x : x + w].mean(2)
    tex = tex - cv2.GaussianBlur(tex, (0, 0), 8)
    t *= (1 + noise(h, w, 5) * 0.025 + tex * 0.006)[..., None]
    if not dark:
        t *= np.linspace(1.05, 0.95, h)[:, None, None]
    over(img, m, x, y, t, 0.97)


def rect(img, x0, y0, x1, y1, col, al):
    r = img[y0:y1, x0:x1]
    r[:] = r * (1 - al) + np.asarray(col, np.float32) * al


def soft_shadow(img, x0, y0, x1, y1, s, al, off=3):
    m = np.zeros((H, W), np.float32)
    m[y0 + off : y1 + off, x0 + off : x1 + off] = 1
    m = cv2.GaussianBlur(m, (0, 0), s)[..., None] * al
    img[:] = img * (1 - m)


BRASS = (92, 128, 150)


def arrow(img, cx, cy, left, hot=False):
    s = 19
    soft_shadow(img, cx - s, cy - s, cx + s, cy + s, 4, 0.55)
    rect(img, cx - s, cy - s, cx + s + 1, cy + s + 1, (14, 18, 20), 1)
    cv2.rectangle(img, (cx - s, cy - s), (cx + s, cy + s), (42, 62, 74), 1)
    cv2.rectangle(img, (cx - s + 3, cy - s + 3), (cx + s - 3, cy + s - 3), BRASS if hot else (64, 92, 110), 1)
    big = np.zeros((39 * 8, 39 * 8), np.uint8)
    c = 39 * 4
    d = 1 if left else -1
    cv2.fillPoly(big, [np.array([[c - d * 62, c], [c + d * 46, c - 66], [c + d * 46, c + 66]])], 255)
    m = cv2.resize(big, (39, 39), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    g = (
        np.linspace(1.08, 0.82, 39)[:, None, None]
        * np.array((190, 210, 222) if not hot else (200, 235, 255), np.float32)
        * np.ones((39, 39, 1), np.float32)
    )
    over(img, m, cx - s, cy - s, np.clip(g, 0, 255))


def menu_row(img, t, y, hover):
    """A line of text that can be clicked, on a strip of light paper when lit"""
    if hover:
        w, h = 335, 25
        soft_shadow(img, CX - w, y - h, CX + w, y + h, 6, 0.55)
        p = paper[640 : 640 + 2 * h, 1100 : 1100 + 2 * w]
        p = (p - p.mean((0, 1))) * 1.1 + np.array((116, 146, 160), np.float32)
        p = p * np.linspace(1.1, 0.88, 2 * h)[:, None, None]
        e = np.ones((2 * h, 2 * w), np.float32)
        e = np.minimum(
            np.clip(np.minimum(np.arange(2 * w), np.arange(2 * w)[::-1]) / 70, 0, 1)[None] ** 0.8, e
        )
        jag = noise(2 * h, 2 * w, 2) * 0.12
        e = np.clip(e + jag * (e < 0.98), 0, 1)
        over(img, e, CX - w, y - h, p, 0.97)
        for q, c in ((y - h, (34, 46, 52)), (y + h - 1, (24, 32, 36))):
            over(img, e[:1], CX - w, q, c, 0.8)
        write(img, t, CX, y, 26, 2, (26, 20, 14), dark=True)
    else:
        write(img, t, CX, y, 26, 2, (226, 218, 176))


def mode_box(img, y, hover):
    x0, x1, y0, y1 = CX - 204, CX + 204, y - 19, y + 19
    soft_shadow(img, x0, y0, x1, y1, 5, 0.5)
    rect(img, x0, y0, x1, y1, (16, 22, 25), 0.9)
    img[y0 : y0 + 2, x0:x1] *= 0.4
    img[y1 - 1 : y1, x0:x1] = img[y1 - 1 : y1, x0:x1] * 0.5 + np.array((60, 84, 98)) * 0.5
    arrow(img, x0 - 20, y, True, hover)
    arrow(img, x1 + 20, y, False, hover)


def menu(title, hover, rows, modes=None):
    """A column of texts. `modes`: y of the box with an arrow at each side"""
    global rng
    rng = np.random.default_rng(11)
    img = bg.copy()
    # quiet, wide falloff behind the column keeps small lettering readable
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img *= (1 - 0.26 * np.exp(-((((xx - CX) / 400) ** 2 + ((yy - 530) / 250) ** 2) ** 1.5)))[..., None]
    img *= (1 - 0.22 * np.clip((np.hypot((xx - CX) / 1100, (yy - 540) / 720) - 0.62) / 0.6, 0, 1))[..., None]
    write(img, title, CX, 172, 48, 4, (236, 220, 198))
    if modes:
        mode_box(img, modes, hover)
    for t, y in rows:
        menu_row(img, t, y, hover)
    img[::3] *= 0.955  # original scan-line look, at native resolution
    return np.clip(img + rng.uniform(-0.5, 0.5, img.shape), 0, 255).astype(np.uint8)


CREAM = (226, 218, 176)
LX = 390
RX = 1060
CAP = 23


def textw(t, cap, track):
    m, _ = lettering(t, cap, track, 0.75)
    xs = np.where(m.max(0) > 0.3)[0]
    return xs[0], xs[-1], m.shape[1]


def left(img, t, x, cy, cap=CAP, rgb=CREAM, track=2):
    st = rng.bit_generator.state
    a, b, w = textw(t, cap, track)
    rng.bit_generator.state = st
    write(img, t, x - a + w / 2, cy, cap, track, rgb)


def lit(mask, tone, light=(-0.6, -0.8), amt=1.0, s=1.5):
    """bevelled metal from a height mask"""
    g = cv2.GaussianBlur(mask, (0, 0), s)
    gx = cv2.Sobel(g, -1, 1, 0, scale=0.25)
    gy = cv2.Sobel(g, -1, 0, 1, scale=0.25)
    return np.clip(tone * (1 + amt * -(gx * light[0] + gy * light[1]))[..., None], 0, 255)


def paste_ss(img, x, y, w, h, draw):
    """draw(col,cov) on a 4x canvas, then reduce"""
    S = 4
    col = np.zeros((h * S, w * S, 3), np.float32)
    cov = np.zeros((h * S, w * S), np.float32)
    draw(col, cov, S)
    pm = cv2.resize(col * cov[..., None], (w, h), interpolation=cv2.INTER_AREA)
    k = cv2.resize(cov, (w, h), interpolation=cv2.INTER_AREA)
    if img is None:
        return pm, k
    r = img[y : y + h, x : x + w]
    r[:] = r * (1 - k[..., None]) + pm


def rrect(shape, x0, y0, x1, y1, r):
    m = np.zeros(shape, np.uint8)
    cv2.rectangle(m, (x0 + r, y0), (x1 - r, y1), 255, -1)
    cv2.rectangle(m, (x0, y0 + r), (x1, y1 - r), 255, -1)
    for a in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
        cv2.circle(m, a, r, 255, -1)
    return m.astype(np.float32) / 255


def ball(col, cov, cx, cy, r, tone):
    yy, xx = np.mgrid[0 : cov.shape[0], 0 : cov.shape[1]].astype(np.float32)
    u = (xx - cx) / r
    v = (yy - cy) / r
    d = u * u + v * v
    m = d <= 1
    z = np.sqrt(np.clip(1 - d, 0, 1))
    L = np.clip(-0.5 * u - 0.62 * v + 0.6 * z, 0, 1)
    H_ = np.clip(-0.42 * u - 0.52 * v + 0.74 * z, 0, 1) ** 22
    c = np.asarray(tone, np.float32) * (0.28 + 1.0 * L)[..., None] + H_[..., None] * np.array((190, 215, 225))
    col[m] = np.clip(c, 0, 255)[m]
    cov[m] = 1


def rail(img, x0, x1, cy, n):
    soft_shadow(img, x0, cy - 4, x1, cy + 5, 3, 0.6, 4)
    h = 36
    y = cy - 18
    w = x1 - x0 + 36
    X = x0 - 18

    def d(col, cov, S):
        prof = [
            (-5, (46, 66, 74)),
            (-4, (150, 178, 186)),
            (-3, (120, 146, 154)),
            (-2, (52, 66, 70)),
            (-1, (38, 50, 54)),
            (0, (34, 46, 50)),
            (1, (48, 64, 68)),
            (2, (104, 130, 136)),
            (3, (74, 96, 102)),
            (4, (26, 36, 40)),
        ]
        for o, c in prof:
            a = (18 + o) * S
            col[a : a + S, 18 * S : (w - 18) * S] = c
            cov[a : a + S, 18 * S : (w - 18) * S] = 1
        for i in range(1, n):
            px = int((18 + (x1 - x0) * i / n) * S)
            ball(col, cov, px, (18 - 7) * S, 3.2 * S, (150, 186, 196))
            ball(col, cov, px, (18 + 7) * S, 2.6 * S, (84, 116, 126))
        for px in (18, w - 18):
            ball(col, cov, px * S, 18 * S, 10 * S, (70, 104, 120))
            yy, xx = np.mgrid[0 : cov.shape[0], 0 : cov.shape[1]]
            q = np.hypot(xx - px * S, yy - 18 * S)
            m = (q > 8.1 * S) & (q < 9.0 * S)
            col[m] = (60, 88, 104)
            ball(col, cov, px * S, 18 * S, 7.6 * S, (110, 164, 186))

    soft_shadow(img, x0 - 9, cy - 9, x0 + 9, cy + 9, 4, 0.5)
    soft_shadow(img, x1 - 9, cy - 9, x1 + 9, cy + 9, 4, 0.5)
    paste_ss(img, X, y, w, h, d)


TW, TH = 64, 76  # sprite size; the pin itself is 38x50


def thumb(hot):
    """colour + coverage, shadow included"""

    def d(col, cov, S):
        sh = (TH * S, TW * S)
        X0, Y0, X1, Y1 = 13 * S, 11 * S, 51 * S, 61 * S
        o = rrect(sh, X0, Y0, X1, Y1, 6 * S)
        b = rrect(sh, X0 + 3 * S, Y0 + 3 * S, X1 - 3 * S, Y1 - 3 * S, 4 * S)
        c = rrect(sh, X0 + 8 * S, Y0 + 8 * S, X1 - 8 * S, Y1 - 8 * S, 2 * S)
        rim = lit(
            o + b, np.full(sh + (3,), 1, np.float32) * np.array((44, 78, 112), np.float32), amt=9, s=S * 1.2
        )
        gold = lit(
            b - c * 0.9,
            np.full(sh + (3,), 1, np.float32)
            * np.array((116, 176, 204) if not hot else (150, 220, 250), np.float32),
            amt=7,
            s=S * 0.9,
        )
        yy = np.linspace(0, 1, sh[0])[:, None]
        core = (
            np.array((112, 134, 140), np.float32)
            * (1.25 - 0.75 * yy)[..., None]
            * np.ones(sh + (1,), np.float32)
        )
        rows = np.arange(sh[0])
        y = (rows - (Y0 + 8 * S)) / S
        core *= (1 - 0.42 * ((y % 5) < 2) * (y > 10))[:, None, None]
        core[(rows // 1) < Y0 + 12 * S] *= 1.15
        if hot:
            core *= 1.25
        core *= (1 + 0.06 * noise(sh[0], sh[1], S * 0.7))[..., None]
        for m, t in ((o, rim), (b, gold), (c, np.clip(core, 0, 255))):
            col[:] = np.where(m[..., None] > 0, t, col)
            cov[m > 0] = 1

    pm, k = paste_ss(None, 0, 0, TW, TH, d)
    s = np.zeros((TH, TW), np.float32)
    s[14:66, 16:56] = 1
    s = cv2.GaussianBlur(s, (0, 0), 3.2) * 0.62
    s *= (
        np.clip(np.minimum.reduce([np.arange(TW), np.arange(TW)[::-1]]) / 4, 0, 1)[None]
        * np.clip(np.minimum(np.arange(TH), np.arange(TH)[::-1]) / 4, 0, 1)[:, None]
    )
    a = k + s * (1 - k)
    return np.clip(pm / np.maximum(a, 1e-4)[..., None], 0, 255), a


def plate(img, cx, cy, w, h, text, hot, strip=42):
    """`strip`: height of the lit part"""
    x = cx - w // 2
    y = cy - h // 2
    soft_shadow(img, x, y, x + w, y + h, 9, 0.7, 5)

    def d(col, cov, S):
        sh = (h * S, w * S)
        o = rrect(sh, 0, 0, w * S - 1, h * S - 1, 18 * S)
        f = rrect(sh, 3 * S, 3 * S, w * S - 3 * S, h * S - 3 * S, 16 * S)
        i = rrect(sh, 13 * S, 13 * S, w * S - 13 * S, h * S - 13 * S, 8 * S)
        q = rrect(sh, 16 * S, 16 * S, w * S - 16 * S, h * S - 16 * S, 6 * S)
        n1 = cv2.resize(noise(h, w, 1.1), (w * S, h * S))
        n2 = cv2.resize(noise(h, w // 6, 2), (w * S, h * S))
        frame = (
            lit(
                f - i,
                np.full(sh + (3,), 1, np.float32) * np.array((58, 64, 72), np.float32),
                amt=11,
                s=S * 1.3,
            )
            * (1 + 0.07 * n1 + 0.09 * n2)[..., None]
        )
        inner = (
            np.full(sh + (3,), 1, np.float32)
            * np.array((24, 30, 34), np.float32)
            * (1 + 0.10 * n2 + 0.06 * n1)[..., None]
        )
        e = cv2.GaussianBlur(q, (0, 0), 7 * S)
        inner *= (0.45 + 0.75 * e)[..., None]
        for m, t in (
            (o, np.zeros(sh + (3,)) + (10, 13, 15)),
            (f, np.clip(frame, 0, 255)),
            (i, np.zeros(sh + (3,)) + (7, 9, 10)),
            (q, np.clip(inner, 0, 255)),
        ):
            col[:] = np.where(m[..., None] > 0, t, col)
            cov[m > 0] = 1
        for a in (17, w - 17):
            for b in (17, h - 17):
                ball(col, cov, a * S, b * S, 5.4 * S, (22, 26, 30))
                ball(col, cov, a * S, b * S, 4.2 * S, (120, 136, 146))

    paste_ss(img, x, y, w, h, d)
    if hot:
        ww, hh = w // 2 - 20, strip // 2
        p = paper[640 : 640 + 2 * hh, 1100 : 1100 + 2 * ww]
        p = (p - p.mean((0, 1))) * 1.1 + np.array((116, 146, 160), np.float32)
        p = p * np.linspace(1.08, 0.88, 2 * hh)[:, None, None]
        e = np.ones((2 * hh, 2 * ww), np.float32)
        # The frame is lit from the left, so its dark edge looks wider there: 1 pixel makes up for it.
        over(img, e, cx - ww - 1, cy - hh, p, 0.95)
        write(img, text, cx, cy, 22, 2, (26, 20, 14), dark=True)
    else:
        write(img, text, cx, cy, 22, 2, CREAM)


def base(title, cy, ry):
    global rng
    rng = np.random.default_rng(11)
    img = bg.copy()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img *= (1 - 0.30 * np.exp(-((((xx - CX) / 690) ** 2 + ((yy - cy) / ry) ** 2) ** 2)))[..., None]
    img *= (1 - 0.22 * np.clip((np.hypot((xx - CX) / 1100, (yy - 540) / 720) - 0.62) / 0.6, 0, 1))[..., None]
    write(img, title, CX, 172, 48, 4, (236, 220, 198))
    return img


def finish(img):
    img = img.copy()
    img[::3] *= 0.955
    return np.clip(img + np.random.default_rng(3).uniform(-0.5, 0.5, img.shape), 0, 255).astype(np.uint8)


def field(img, x0, y0, x1, y1):
    soft_shadow(img, x0, y0, x1, y1, 5, 0.5)
    rect(img, x0, y0, x1, y1, (16, 22, 25), 0.9)
    img[y0 : y0 + 2, x0:x1] *= 0.4
    img[y1 - 1 : y1, x0:x1] = img[y1 - 1 : y1, x0:x1] * 0.5 + np.array((60, 84, 98)) * 0.5


# slider: label, y, original (left, top, width, end pad), panel field, HD x of value 0, kind, rail divisions, preview value 0..1
PIN = 18
Z = 2
SOUND = [
    ("MASTER VOLUME", 352, (354, 108, 256, 16), 0xCC, RX + 32, "", 7, 1),
    ("MUSIC VOLUME", 432, (354, 149, 256, 16), 0xC8, RX + 32, "", 7, 0.8),
    ("SFX VOLUME", 512, (354, 189, 256, 16), 0xD8, RX + 32, "", 7, 1),
    ("ALLIED SOLDIERS VOLUME", 592, (354, 230, 256, 16), 0xD0, RX + 32, "", 7, 0.6),
    ("BRIEFING VOICES VOLUME", 672, (354, 268, 256, 16), 0xD4, RX + 32, "", 7, 1),
    ("IN-GAME MUSIC", 792, (248, 349, 187, 66), 0xDC, RX + 122, "onoff", 2, 0),
]
GAME = [
    ("MACHINE PERFORMANCE", 560, (375, 229, 137, 18), 0xD4, RX + 32, "value", 2, 1),
    ("MEMORY USE", 640, (326, 274, 194, 68), 0xD8, RX + 32, "value", 1, 0),
    ("DISPLAY SOUND AREA", 752, (274, 351, 194, 68), 0xD0, RX + 122, "onoff", 2, 0),
    ("TOOLTIPS", 832, (274, 393, 194, 68), 0xCC, RX + 122, "onoff", 2, 1),
]
# Not in the game: ModernPatch's own option, same shape as the last two.
ENEMY_VIEW = ("RIGHT CLICK: ENEMY VIEW", 912, (274, 0, 194, 68), 0, RX + 122, "onoff", 2, 1)
VAL = (1320, 1500)


def sliders(title, rows, cy):
    img = base(title, cy, 330)
    for t, y, (ol, ot, ow, op), f, x0, k, n, v in rows:
        left(img, t, LX, y)
        tr = (ow - 2 * op - PIN) * Z
        rail(img, x0 - 32, x0 + tr + 32, y, n)
        if k == "onoff":
            write(img, "ON", x0 - 32 - 54, y, CAP, 2, CREAM)
            write(img, "OFF", x0 + tr + 32 + 62, y, CAP, 2, CREAM)
    return img


def build(kind, hot):
    if kind == "sound":
        return sliders("SOUND OPTIONS", SOUND, 575)
    img = sliders("GAME OPTIONS", GAME + [ENEMY_VIEW], 590)
    left(img, "PERFORMANCE TEST RESULT", LX, 330)
    field(img, RX, 311, RX + 280, 349)
    plate(img, CX, 438, 540, 98, "CHECK PERFORMANCE", hot)
    return img


def slider_layout(rows):
    j = lambda *a: ",".join(map(str, a))
    t = ""
    for i, (_, y, (ol, ot, ow, op), f, x0, k, n, v) in enumerate(rows):
        X = x0 - Z * (op + PIN // 2)
        t += "\n[slider%d]\nto=%s\nfrom=%s\nfield=%d\n" % (
            i,
            j(X, y - 30, X + Z * ow, y + 30),
            j(ol, ol + ow, ot + 15),
            f,
        )
        if k == "value":
            t += "value=" + j(VAL[0], y - 19, VAL[1], y + 19) + "\n"
    return t


def enemy_view_layout(row):
    _, y, (_, _, ow, op), _, x0, *_ = row
    X = x0 - Z * (op + PIN // 2)
    return f"\n[enemyview]\nto={X},{y - 30},{X + Z * ow},{y + 30}\npins={x0},{x0 + Z * (ow - 2 * op - PIN)}\n"


def write_thumb(folder, upright=False):
    """The pin of the sliders, or of a scroll bar; returns its part of the layout"""
    T = [thumb(h) for h in (False, True)]
    if upright:
        T = [(np.rot90(c), np.rot90(a)) for c, a in T]
    save(
        f"{folder}/thumb.bmp",
        np.vstack([np.hstack([c, np.repeat(a[..., None] * 255, 3, 2)]) for c, a in T])
        .round()
        .clip(0, 255)
        .astype(np.uint8),
    )
    size, centre = (f"{TH},{TW}", f"36,{TW - 1 - 32}") if upright else (f"{TW},{TH}", "32,36")
    return f"\n[thumb]\nsize={size}\ncenter={centre}\n"


def write_pack(root, kind):
    """Write one screen in the layout ModernPatch reads"""
    o = f"{root}/{kind}"
    os.makedirs(o, exist_ok=True)
    j = lambda *a: ",".join(map(str, a))
    for n, h in (("normal", False), ("hover", True)):
        save(
            f"{o}/{n}.bmp",
            menu("OPTIONS MENU", h, ROWS, 399) if kind == "options" else finish(build(kind, h)),
        )
    shutil.copyfile(FONT, o + "/font.ttf")
    shutil.copyfile(FONT.with_name("OFL.txt"), o + "/font-license.txt")
    t = "[screen]\nsize=1920,1080\n\n[text]\nfont=Stardos Stencil\nsize=27\n"
    if kind == "options":
        t += "\n[label]\nrect=762,381,1158,417\n"
        C = [((714, 377, 758, 421), (202, 138)), ((1162, 377, 1206, 421), (439, 138))] + [
            ((CX - 335, y - 25, CX + 335, y + 25), (320, q))
            for (_, y), q in zip([("", 502), ("", 586), ("", 670)], (202, 260, 321))
        ]
    else:
        C = [((CX - 270, 389, CX + 270, 487), (320, 185))] if kind == "game" else []
        if kind == "game":
            t += "\n[result]\nrect=" + j(RX, 312, RX + 280, 348) + "\n"
        t += write_thumb(o)
        t += slider_layout(SOUND if kind == "sound" else GAME)
        if kind == "game":
            t += enemy_view_layout(ENEMY_VIEW)
    for i, (a, b) in enumerate(C):
        t += "\n[control%d]\nto=%s\nfrom=%s\n" % (i, j(*a), j(*b))
    Path(o, "layout.ini").write_text(t, encoding="ascii")
