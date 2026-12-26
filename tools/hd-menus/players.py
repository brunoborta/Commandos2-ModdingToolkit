"""HD Players Menu: the collage of photos on 16:9 paper, and the confirmation box."""

import shutil
from pathlib import Path

import cv2
import numpy as np

import background
import screens
from background import u8
from screens import CREAM

SOURCES = {  # as in background.py
    ("PLAYERS", 0): "45a0482c327c56b0b443098cd6baa8f3ab8ecdee44a7f2879389662b8e36281b",
    ("CONFIRMACION", 6): "c9e9cdff32d23027bbbe2be42443a9931500006ce8256e69184a0b51a6494a2a",
}
W, H, CX = 1920, 1080, 960
MARGIN = 107  # columns added on each side of the 640
BUTTONS = (("DELETE", 273, (554, 121)), ("NEW", 336, (554, 149)), ("EDIT", 399, (554, 179)))
BUTTON_X = 1559, 1903  # over the darker bands of the picture
SHAPES = {("CONFIRMACION", 6): (162, 373)}
ACCEPT = CX, 1027, 412, 104
PANEL = 386, 222, 1534, 852
LIST = 402, 237, 1518, 837  # ten rows, like the game's list
NAME_X, NUMBER_X = 418, 1498
ROW_H = 54
BAR_W = 52  # shown over the list's right end when it has more rows
BOX_W, BOX_H = 840, 364
CONFIRM = (("OK", 236), ("CANCEL", 604))
NOTICE = (("OK", 420),)
FONT_SIZE, BOX_FONT_SIZE = 42, 34


def clean(picture):
    """Remove the lettering; the new one covers most of what is filled in here"""
    src = background.descan(picture)
    light = src.mean(2)
    hole = np.zeros((480, 640), np.uint8)

    def ink(x0, y0, x1, y1, level, shadow):
        m = (light[y0:y1, x0:x1] > level).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2)))
        m = cv2.dilate(m, np.ones((7, 7)))
        hole[y0:y1, x0:x1] |= m | np.roll(m, (shadow, shadow), (0, 1))

    ink(150, 34, 498, 78, 135, 4)
    for y0, y1 in ((112, 131), (140, 158), (169, 187)):
        ink(505, y0, 602, y1, 85, 2)
    ink(262, 454, 352, 476, 85, 2)
    # The title's faint shadow copies are dark strokes: a closing fills them.
    closed = cv2.morphologyEx(u8(src), cv2.MORPH_CLOSE, np.ones((13, 13)))
    closed = cv2.GaussianBlur(closed, (0, 0), 1.5).astype(np.float32)
    for y0, y1 in ((12, 46), (68, 92)):
        k = np.zeros((480, 640), np.float32)
        k[y0:y1, 160:515] = 1
        k = cv2.GaussianBlur(k, (0, 0), 3)[..., None] * 0.9
        src = src * (1 - k) + np.minimum(closed, src + 90) * k
    return cv2.inpaint(u8(src), hole * 255, 4, cv2.INPAINT_TELEA)


def smooth(k):
    k = np.clip(k, 0, 1)
    return k * k * (3 - 2 * k)


def lift(picture):
    """Undo the darkening of the game's narrow list, as the new one lies elsewhere"""
    out = picture.astype(np.float32)
    inside = np.concatenate([out[112:345, 176:186], out[112:345, 456:466]], 1).mean((0, 1))
    around = np.concatenate([out[112:345, 158:168], out[112:345, 474:480]], 1).mean((0, 1))
    out[104:352, 171:471] *= around / inside
    frame = np.zeros((480, 640), np.uint8)
    cv2.rectangle(frame, (171, 104), (471, 352), 255, 5)
    return cv2.inpaint(u8(out), frame, 3, cv2.INPAINT_TELEA)


def spread(photo, paper):
    """Move the photos of each side to the edges of the 16:9 screen, the emblem with them.
    The gaps this leaves are around the middle, mostly behind the list."""
    h, w = paper.shape[:2]
    photo, paper = lift(photo).astype(np.float32), paper.astype(np.float32)
    x, y = np.arange(w, dtype=np.float32)[None], np.arange(h, dtype=np.float32)[:, None]
    noise = np.random.default_rng(5).standard_normal((h, w)).astype(np.float32)
    noise = cv2.GaussianBlur(noise, (0, 0), 9)
    noise *= 4 / noise.std()
    low = smooth((y - 88) / 24)  # 0 beside the title, 1 beside the list

    # Upside down below the title: the plain part of the paper is its upper one.
    grain = np.where(y[..., None] < 240, paper, paper[::-1]) - paper.mean((0, 1))
    title, ground = photo[14:100, 470:512].mean((0, 1)) * 0.75, photo[360:460, 440:505].mean((0, 1))
    out = grain * 0.8 + title * (1 - low[..., None]) + ground * low[..., None]
    for shift, k in (
        (MARGIN, smooth((x - 322 + noise) / 40) * smooth((547 - x + noise) / 30) * smooth((y - 200) / 40)),
        (0, smooth((165 + low * 59 - x + noise) / 35)),
        (2 * MARGIN, smooth((x - 684 + low * 24 + noise) / 32)),
    ):
        moved = np.zeros_like(out)
        moved[:, shift : shift + 640] = photo
        out += (moved - out) * k[..., None]
    return u8(out)


def strip(paper, w, h, tone):
    """A piece of light paper, as behind the lit buttons"""
    x = min(1100, W - 60 - w)  # not the torn edge
    p = paper[640 : 640 + h, x : x + w]
    p = (p - p.mean((0, 1))) * 1.1 + np.array(tone, np.float32)
    return p * np.linspace(1.1, 0.88, h)[:, None, None]


def button(img, y, text, hot, paper):
    x0, x1 = BUTTON_X
    if hot:
        screens.soft_shadow(img, x0, y - 23, x1, y + 23, 5, 0.5)
        p = strip(paper, x1 - x0, 46, (116, 146, 160))
        screens.over(img, np.ones((46, x1 - x0), np.float32), x0, y - 23, p, 0.97)
        screens.write(img, text, (x0 + x1) // 2, y, 24, 2, (26, 20, 14), dark=True)
    else:
        screens.rect(img, x0, y - 23, x1, y + 23, (18, 24, 27), 0.62)
        screens.write(img, text, (x0 + x1) // 2, y, 24, 2, CREAM)


def scroll_bar(hot, h=LIST[3] - LIST[1]):
    """The two arrows and the rail between them: colour, then coverage"""
    half = BAR_W // 2
    sheets = []
    # Drawn on black and on white, to tell the coverage of the shadows from the colours.
    for ground in (0, 255):
        box = np.full((H, W, 3), ground, np.float32)
        screens.arrow(box, 200, 200, True, hot)
        box = np.rot90(box[200 - half : 200 + half, 200 - half : 200 + half], -1)
        img = np.full((h, BAR_W, 3), ground, np.float32)
        screens.rect(img, half - 5, BAR_W - 6, half + 6, h - BAR_W + 6, (10, 14, 16), 0.8)
        screens.rect(img, half - 1, BAR_W - 6, half + 2, h - BAR_W + 6, (64, 92, 110), 0.9)
        img[:BAR_W], img[-BAR_W:] = box, box[::-1]
        sheets.append(img)
    cover = np.clip(1 - (sheets[1] - sheets[0]).mean(2, keepdims=True) / 255, 0, 1)
    colour = sheets[0] / np.maximum(cover, 1e-3)
    return np.hstack([colour, np.repeat(cover * 255, 3, 2)])


def draw(hot, paper):
    screens.rng = np.random.default_rng(11)
    img = screens.bg.copy()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    corner = np.clip((np.hypot((xx - CX) / 1100, (yy - 540) / 720) - 0.62) / 0.6, 0, 1)
    img *= (1 - 0.22 * corner)[..., None]
    img *= (1 - 0.35 * np.exp(-((((xx - CX) / 470) ** 2 + ((yy - 124) / 60) ** 2) ** 1.5)))[..., None]
    screens.soft_shadow(img, *PANEL, 4, 0.5, off=0)
    screens.rect(img, *PANEL, (16, 21, 24), 0.66)
    screens.write(img, "PLAYERS MENU", CX, 124, 54, 5, (236, 220, 198))
    for text, y, _ in BUTTONS:
        button(img, y, text, hot, paper)
    screens.plate(img, *ACCEPT, "ACCEPT", hot)
    return screens.finish(img)


def write_files(out, pictures, text):
    for name, picture in zip(("normal", "hover"), pictures):
        screens.save(out / f"{name}.bmp", picture)
    shutil.copyfile(screens.FONT, out / "font.ttf")
    shutil.copyfile(screens.FONT.with_name("OFL.txt"), out / "font-license.txt")
    (out / "layout.ini").write_text(text, encoding="ascii")


def layout(size, controls, font_size=FONT_SIZE):
    j = lambda a: ",".join(map(str, a))
    text = f"[screen]\nsize={j(size)}\n\n[text]\nfont=Stardos Stencil\nsize={font_size}\n"
    for i, (to, source) in enumerate(controls):
        text += f"\n[control{i}]\nto={j(to)}\nfrom={j(source)}\n"
    return text


def build(root, picture, wide, upscale):
    """`wide` is the 16:9 paper before upscaling. Replaces the background in `screens`."""
    paper = screens.bg
    screens.set_background(*upscale(spread(clean(picture), wide)))
    screens.paper = paper  # plain paper for the lit buttons, without bits of the photos
    x0, x1 = BUTTON_X
    cx, cy, w, h = ACCEPT
    controls = [((x0, y - 23, x1, y + 23), source) for _, y, source in BUTTONS]
    controls.append(((cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2), (308, 462)))
    text = layout((W, H), controls)
    text += f"\n[list]\nrect={','.join(map(str, LIST))}\nname={NAME_X}\nnumber={NUMBER_X}\n"
    list_w = LIST[2] - LIST[0]
    text += f"row={list_w},{ROW_H}\n\n[scroll]\nrect={LIST[2] - BAR_W},{','.join(map(str, LIST[1:]))}\n"
    out = Path(root, "players")
    out.mkdir()
    text += screens.write_thumb(out, upright=True)
    # A little darker than the lit buttons.
    screens.save(out / "row.bmp", u8(strip(paper, list_w, ROW_H, (98, 124, 137))))
    screens.save(out / "bar.bmp", u8(np.vstack([scroll_bar(hot) for hot in (False, True)]).round()))
    write_files(out, [draw(hot, paper) for hot in (False, True)], text)


def build_box(root, name, buttons, picture, upscale):
    """A message box and its buttons. Black is transparent (the rounded corners)."""
    h, w = picture.shape[:2]
    general, swinir = upscale(u8(background.descan(picture)))
    big = general.astype(np.float32) * 0.6 + swinir.astype(np.float32) * 0.4
    big = cv2.resize(big, (BOX_W, BOX_H), interpolation=cv2.INTER_AREA)
    outside = np.zeros((h + 2, w + 2), np.uint8)
    solid = (picture.max(2) > 12).astype(np.uint8)
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if not solid[corner[1], corner[0]]:
            cv2.floodFill(solid, outside, corner, 0, flags=4 | cv2.FLOODFILL_MASK_ONLY | 255 << 8)
    inside = 255 - outside[1:-1, 1:-1]
    inside = cv2.resize(inside, (BOX_W, BOX_H), interpolation=cv2.INTER_CUBIC) > 127
    x, y = (W - BOX_W) // 2, (H - BOX_H) // 2
    pictures = []
    for hot in (False, True):
        screens.rng = np.random.default_rng(11)
        img = np.zeros((H, W, 3), np.float32)
        img[y : y + BOX_H, x : x + BOX_W] = big
        for text, cx in buttons:
            screens.plate(img, x + cx, y + 258, 250, 92, text, hot)
        img = np.maximum(screens.finish(img)[y : y + BOX_H, x : x + BOX_W], 10)
        pictures.append(np.where(inside[..., None], img, 0).astype(np.uint8))
    controls = [((cx - 125, 212, cx + 125, 304), (1, 1)) for _, cx in buttons]
    text = layout((BOX_W, BOX_H), controls, BOX_FONT_SIZE)
    text += f"\n[message]\nrect=50,50,{BOX_W - 50},196\n"
    out = Path(root, name)
    out.mkdir()
    write_files(out, pictures, text)
