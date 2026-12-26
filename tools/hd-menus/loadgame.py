"""HD Load Game screen, opened by SAVED GAMES on the Missions screen."""

from pathlib import Path

import cv2
import numpy as np

import background
import missions
import players
import screens
from background import u8
from players import smooth
from screens import CREAM

SOURCES = {("LOADSAVE", 0): "6dbefe0598cd35480fc9eca5acca2ac7bbee5c310789140ddb2977a42562d74b"}
W, H, CX = 1920, 1080, 960
WIDE = missions.WIDE
LIST = 76, 232, 1844, 752  # ten rows, all the game has
STRIP_H, FONT_SIZE = 46, missions.FONT_SIZE
NAME_X, DATE_X, TIME_X, SLOT_X = 110, 1240, 1480, 1814  # the last one is the right edge
QUICKLOAD = 66, 803, 1854, 874
START = CX, 1027, 412, 104


def remove(src):
    """Take away the title with its shadow copies"""
    closed = cv2.morphologyEx(u8(src), cv2.MORPH_CLOSE, np.ones((19, 19)))
    closed = cv2.GaussianBlur(closed, (0, 0), 2).astype(np.float32)
    k = np.zeros((480, 640), np.float32)
    k[10:77, 95:565] = 1
    k = cv2.GaussianBlur(k, (0, 0), 4)[..., None]
    k[78:] = 0
    return src * (1 - k) + np.minimum(closed, src + 90) * k


def widen(picture, paper):
    """The 16:9 screen without the title and the buttons. The emblem keeps its shape."""
    src, paper = remove(background.descan(picture)), paper.astype(np.float32)
    out = missions.stretch(src, [(0, 0), (60, 60), (160, 265), (484, 589), (580, 794), (640, WIDE)])
    for rows in ((78, 89), (346, 357), (388, 400)):
        missions.edge(out, src, rows, (60, 794), (60, 240))
    # QUICKLOAD's metal: both ends as they are, more of it instead of the text.
    out[356:389, 22:240], out[356:389, 604:836] = src[356:389, 22:240], src[356:389, 390:622]
    missions.edge(out, src, (356, 389), (232, 612), (392, 590))
    lower = missions.stretch(src, [(0, 0), (110, 110), (228, 330), (395, 520), (530, 744), (640, WIDE)])
    x, y = np.arange(WIDE, dtype=np.float32)[None], np.arange(480, dtype=np.float32)[:, None]
    k = smooth((y - 399) / 5)[..., None]
    out = out * (1 - k) + lower * k
    # Plain paper where the title and START were.
    grain = np.where(y[..., None] < 240, paper, paper[::-1]) - paper.mean((0, 1))
    k = (smooth((y - 422) / 8) * smooth((x - 318) / 14) * smooth((534 - x) / 14))[..., None]
    out = out * (1 - k) + (grain * 0.9 + src[402:424, 240:380].mean((0, 1))) * k
    k = smooth((y - 8) / 14) * smooth((78 - y) / 2) * smooth((x - 120) / 60) * smooth((734 - x) / 60)
    k = k * (0.8 + 0.2 * smooth((x - 240) / 40) * smooth((614 - x) / 40))
    k = k[..., None]
    return u8(out * (1 - k) + (grain * 0.9 + src[14:74, 110:560].mean((0, 1))) * k)


def draw(hot):
    screens.rng = np.random.default_rng(11)
    img = screens.bg.copy()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img *= (1 - 0.45 * np.exp(-((((xx - CX) / 470) ** 2 + ((yy - 97) / 56) ** 2) ** 1.5)))[..., None]
    screens.write(img, "LOAD GAME", CX, 97, 54, 5, (236, 220, 198))
    x0, y0, x1, y1 = QUICKLOAD
    y = (y0 + y1) // 2 + 2
    if hot:
        img[y0:y1, x0:x1] *= 1.12
        screens.write(img, "QUICKLOAD", CX, y, 30, 4, CREAM)
    else:
        screens.write(img, "QUICKLOAD", CX, y, 30, 4, (26, 20, 14), dark=True)
    screens.plate(img, *START, "START", hot)
    return screens.finish(img)


def build(root, picture, wide, upscale):
    """`wide` is the 16:9 paper before upscaling. Replaces the background in `screens`."""
    screens.set_background(*upscale(wide))
    paper = screens.bg
    screens.set_background(*upscale(widen(picture, wide)))
    screens.paper = paper
    cx, cy, w, h = START
    controls = [((cx - w // 2, cy - h // 2, cx + w // 2, H), (312, 455)), (QUICKLOAD, (322, 375))]
    text = players.layout((W, H), controls, FONT_SIZE)
    row_w = LIST[2] - LIST[0]
    text += (
        f"\n[list]\nrect={','.join(map(str, LIST))}\nname={NAME_X}\nnumber={SLOT_X}\nrow={row_w},{STRIP_H}\n"
    )
    text += f"\n[saves]\ndate={DATE_X}\ntime={TIME_X}\n"
    out = Path(root, "load")
    out.mkdir()
    half = players.strip(paper, (row_w + 1) // 2, STRIP_H, (98, 124, 137))
    screens.save(out / "row.bmp", u8(np.hstack([half, half[:, ::-1]])[:, :row_w]))
    players.write_files(out, [draw(hot) for hot in (False, True)], text)
