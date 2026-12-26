"""HD Medals screen: the red board, a medal for each mission with every point."""

from pathlib import Path

import cv2
import numpy as np

import background
import missions
import players
import screens
from background import u8
from players import smooth

SOURCES = {
    ("CONDEC", 0): "c2174cb14deda5227d0b7b8b8c833ce85db6e7240e286c5546e3778beb7946aa",
    ("CONDEC", 1): "06c7a219886200488d8215315f136b0a076958b2bee8030e16414e1e646d2555",
}
SHAPES = {("CONDEC", 1): (183, 91)}
W, H, CX, WIDE = 1920, 1080, 960, missions.WIDE
MEDAL_W, MEDAL_H = 205, 412
RING = 84  # row where the star begins, under the ribbon
X, Y = [47 + 114 * i for i in range(5)], (74, 267)  # in the game; so far apart there
GAP = 36  # more room at each side of a medal


def place(x):
    """Where a medal's left edge goes in the 16:9 picture"""
    return x + GAP * ((x - 47) // 114 + 1) - 1


def remove(src):
    closed = cv2.morphologyEx(u8(src), cv2.MORPH_CLOSE, np.ones((21, 21)))
    closed = cv2.GaussianBlur(closed, (0, 0), 2).astype(np.float32)
    k = np.zeros((480, 640), np.float32)
    k[6:48, 225:415] = 1
    k = cv2.GaussianBlur(k, (0, 0), 3)[..., None]
    return src * (1 - k) + np.minimum(closed, src + 90) * k


def widen(picture, paper):
    src = remove(background.descan(picture))
    knots = [(0, 0), (40, 40)]
    for x in X:
        knots += [(x - 4, place(x) - 4), (x + 95, place(x) + 95)]
    out = missions.stretch(src, knots + [(600, WIDE - 40), (640, WIDE)])
    # Between the medals the felt was stretched: keep its shades, with the grain of a plain part.
    felt = src[266:330, 60:580]
    felt = felt - cv2.GaussianBlur(felt, (0, 0), 4)
    felt = np.hstack([felt, felt[:, ::-1]])[:, :WIDE]
    felt = np.vstack([felt, felt[::-1]] * 4)[:480]
    column = np.arange(WIDE, dtype=np.float32)
    k = smooth((column - 38) / 6) * smooth((WIDE - 38 - column) / 6)
    for x in X:
        k = k * (1 - smooth((column - place(x) + 8) / 8) * smooth((place(x) + 99 - column) / 8))
    y = np.arange(480, dtype=np.float32)[:, None]
    k = (k[None] * smooth((y - 72) / 6) * smooth((450 - y) / 6))[..., None]
    out = out * (1 - k) + (cv2.GaussianBlur(out, (0, 0), 6) + felt) * k
    for rows in ((48, 66), (454, 470)):
        missions.edge(out, src, rows, (70, WIDE - 70), (80, 560))
    # Plain paper where the title was.
    paper = paper.astype(np.float32)
    x, y = np.arange(WIDE, dtype=np.float32)[None], np.arange(480, dtype=np.float32)[:, None]
    k = (smooth((y - 6) / 8) * smooth((48 - y) / 3) * smooth((x - 60) / 60) * smooth((794 - x) / 60))[
        ..., None
    ]
    return u8(out * (1 - k) + (paper - paper.mean((0, 1)) + src[8:46, 60:210].mean((0, 1))) * k)


def medal(frame, upscale):
    """Colour and coverage"""
    big = missions.blend(upscale(frame))
    # The frame has specks and a dark rim around the ribbon; the star is black inside.
    cover = (frame.max(2) > 24).astype(np.uint8)
    star = cover[RING:].copy()
    outline, _ = cv2.findContours(star, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cover[RING:] = cv2.drawContours(star, outline, -1, 1, -1)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(cover)
    keep = [n for n in range(1, count) if stats[n, cv2.CC_STAT_AREA] > 12]
    cover = cv2.GaussianBlur(np.isin(labels, keep).astype(np.float32), (0, 0), 0.6)
    colour = cv2.resize(big, (MEDAL_W, MEDAL_H), interpolation=cv2.INTER_AREA)
    cover = cv2.resize(cover, (MEDAL_W, MEDAL_H), interpolation=cv2.INTER_CUBIC)
    return colour, np.clip((cover - 0.5) * 2.2 + 0.4, 0, 1)


def draw(star=None):
    """The board, empty or with the ten medals"""
    screens.rng = np.random.default_rng(11)
    img = screens.bg.copy()
    screens.write(img, "MEDALS", CX, 68, 40, 5, (236, 220, 198))
    if star:
        colour, cover = star
        shadow = cv2.GaussianBlur(np.pad(cover, 24), (0, 0), 7)
        for x, y in places():
            screens.over(img, shadow, x - 24 + 8, y - 24 + 10, (4, 4, 16), 0.6)
            screens.over(img, cover, x, y, colour)
    return screens.finish(img)


def places():
    return [(round(place(x) * 2.25), round(y * 2.25)) for y in Y for x in X]


def build(root, frames, wide, upscale):
    """`wide` is the 16:9 paper before upscaling. Replaces the background in `screens`."""
    screens.set_background(*upscale(widen(frames["CONDEC", 0], wide)))
    star = medal(frames["CONDEC", 1], upscale)
    source = [(x + 45, y + 125) for y in Y for x in X]
    controls = [((x, y, x + MEDAL_W, y + MEDAL_H), s) for (x, y), s in zip(places(), source)]
    text = players.layout((W, H), controls, 34)
    text += "\n[medals]\ncount=10\n"
    out = Path(root, "medals")
    out.mkdir()
    players.write_files(out, [draw(), draw(star)], text)
