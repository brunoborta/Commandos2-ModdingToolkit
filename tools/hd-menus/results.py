"""HD screens of a mission's end: completed, its results and the medal, or failed."""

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

SOURCES = {
    ("INTENDENCIA", 0): "74a57ca680fa055471f7657ea03a87d613abbc9a605c08425ca601195ae76242",
    ("INTENDENCIA_PLUS", 0): "95039bdaef91463bbda8b3c214feed77c2a5a59f8fe2732b927ad4bc8f881405",
    ("SCORE", 0): "cdf5f8fe16c81fdaf13701f1d290f56d633904a4bfe6d1cddfea1da68a3c34b2",
    ("SCORE", 1): "d8cfa4ef87e3678b54b8be29543ecd430b87f25baad947e2626386f48fd720a2",
    ("SCORE", 3): "dde2923d15038db49ac45591a541d78606f721c61f9719dd3db028f1b309f6c9",  # a medal
}
# Where the original 2001 version (GOG) has another frame: it says "neutralised" and has no Continue button.
GOG = {
    ("SCORE", 0): (0, "daf2ff6d1c03ec4d02bfb78292f7280848456367a838f7ec5e69c5b8fca6b01f"),
    ("SCORE", 3): (2, SOURCES["SCORE", 3]),
}
SHAPES = {("SCORE", 3): (35, 24)}
FOLDERS = {"INTENDENCIA": "INTENDENCIA", "INTENDENCIA_PLUS": "INTENDENCIA"}
W, H, CX, WIDE = 1920, 1080, 960, missions.WIDE
SHIFT = WIDE - 640
TITLE = (236, 220, 198)

ROWS = [
    "MISSION TIME:",
    "SECONDARY OBJECTIVES:",
    "NEUTRALIZED ENEMIES:",
    "NEUTRALIZED ENEMIES W/O SHOOTING:",
    "NEUTRALIZED ENEMIES W/O KILLING:",
    "NOT BEING INJURED:",
    "NOT BEING DETECTED:",
    "VISITED AREAS:",
    "MERIT:",
]
ROW_X, ROW_Y, ROW_H = 84, 152, 91
MEDAL_X, MEDAL_STEP = 940, 84  # centres
MEDAL_W, MEDAL_H = 54, 79
FACTS = [("ELAPSED TIME:", 230), ("DIFFICULTY:", 410), ("TIMES LOADED:", 590), ("MISSION KEY:", 770)]
FACT_X = 1514, 1888
PROMOTION = 200, 1016, 1700, 1070
AWARD = [("YOU HAVE BEEN AWARDED", 380), ("A MEDAL FOR YOUR PERFORMANCE", 459), ("IN THIS MISSION.", 538)]

CONTINUE = CX, 1000, 412, 104
CONTINUE_FROM = 320, 451  # on the original


def zoom(src, scale, top):
    """Enlarge a picture and keep 480 rows of it, from `top` on"""
    big = cv2.resize(src, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return big[top : top + 480]


def without_letters(src, letters, reach):
    """Fill what lies up to `reach` pixels from the letters with their surroundings"""
    letters = letters.astype(np.uint8)
    letters[2:, 2:] |= letters[:-2, :-2]  # their shadow
    hole = cv2.dilate(letters, np.ones((2 * reach + 1, 2 * reach + 1)))
    filled = cv2.inpaint(u8(src), hole, 4, cv2.INPAINT_TELEA).astype(np.float32)
    grain = np.random.default_rng(3).standard_normal(hole.shape).astype(np.float32) * 5
    k = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 1)[..., None]
    return src * (1 - k) + (cv2.GaussianBlur(filled, (0, 0), 1.5) + grain[..., None]) * k


def inside(boxes):
    """Rows and columns of each box: x0, y0, x1, y1"""
    k = np.zeros((480, 640), bool)
    for x0, y0, x1, y1 in boxes:
        k[y0:y1, x0:x1] = True
    return k


def widen_completed(picture):
    """The soldiers and the emblem keep their shape: only the gaps between them stretch"""
    src = zoom(background.descan(picture), 1.15, 66)
    return u8(missions.stretch(src, [(0, 0), (215, 215), (325, 392), (512, 579), (570, 688), (736, WIDE)]))


def widen_failed(picture):
    """The emblem a little smaller, in the middle and clear of the button, and the bar alike at both sides"""
    src = background.descan(picture)
    src[430:] = src[:36].mean(0)  # without the bar of the button, which has its own now
    scale = 0.92
    # The emblem's middle is at column 315 and its top at row 45.
    move = np.float32([[scale, 0, WIDE / 2 - 315 * scale], [0, scale, 32 - 45 * scale]])
    out = cv2.warpAffine(src, move, (WIDE, 480), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    x, y = np.arange(WIDE, dtype=np.float32)[None], np.arange(480, dtype=np.float32)[:, None]
    sides = cv2.GaussianBlur(out, (0, 0), 24, sigmaY=0.6)
    bar = (smooth((y - 196) / 4) * smooth((282 - y) / 4))[..., None]
    out += (np.maximum(sides, sides[:, ::-1]) - sides) * bar
    away = np.hypot((x - WIDE / 2) / 520, (y - 240) / 330)[..., None]
    return u8(out * (1.45 - 1.05 * smooth(away * 0.95)))


def widen_results(picture, paper):
    """All the room goes to the left panel"""
    src, paper = background.descan(picture), paper.astype(np.float32)
    labels = [(26, 50, 204, 396), (460, 96, 614, 118), (460, 176, 614, 198), (460, 256, 614, 278)]
    light = src.mean(2)
    around = cv2.medianBlur(u8(light), 31).astype(np.float32)
    src = without_letters(src, inside(labels + [(460, 336, 614, 358)]) & (np.abs(light - around) > 16), 2)
    out = missions.stretch(src, [(0, 0), (60, 60), (370, 370 + SHIFT), (640, WIDE)])
    for rows in ((34, 48), (426, 440)):
        missions.edge(out, src, rows, (70, 370 + SHIFT), (75, 180))
    # Plain paper where the title was.
    x, y = np.arange(WIDE, dtype=np.float32)[None], np.arange(480, dtype=np.float32)[:, None]
    k = (smooth((x - 170) / 80) * smooth((730 - x) / 80) * smooth((34 - y) / 2))[..., None]
    tone = src[6:30, 90:185].mean((0, 1))
    return u8(out * (1 - k) + (paper - paper[40:80].mean((0, 1)) + tone) * k)


def widen_award(picture, paper):
    """The face stays in the middle, on more of the paper"""
    flat, paper = picture.max(2), paper.astype(np.float32)
    title = inside([(86, 24, 536, 62)]) & (picture.min(2) > 120)
    text = inside([(114, 188, 524, 216), (44, 228, 594, 256), (180, 268, 458, 296)]) & (flat < 16)
    src = without_letters(without_letters(background.descan(picture), title, 4), text, 4)
    src = zoom(src, 1.15, 62)
    x = np.arange(WIDE, dtype=np.float32)[None]
    noise = np.random.default_rng(5).standard_normal((480, WIDE)).astype(np.float32)
    noise = cv2.GaussianBlur(noise, (0, 0), 9)
    noise *= 5 / noise.std()
    left = (WIDE - src.shape[1]) // 2
    face = cv2.copyMakeBorder(src, 0, 0, left, WIDE - src.shape[1] - left, cv2.BORDER_REFLECT)
    # The left side of the paper twice: the emblem is on the right one.
    paper = np.hstack([paper[:, : WIDE // 2], paper[:, : WIDE // 2][:, ::-1]])
    sides = paper - cv2.GaussianBlur(paper, (0, 0), 24) + cv2.GaussianBlur(face, (0, 0), 24)
    k = (smooth((x - left - 14 + noise) / 40) * smooth((WIDE - left - 14 - x + noise) / 40))[..., None]
    return u8(sides * (1 - k) + face * k)


def medal(frame, upscale):
    """Colour beside coverage, with a soft shadow"""
    padded = np.pad(frame, ((8, 8), (8, 8), (0, 0)))
    colour = missions.blend(upscale(padded[..., :3]))[32:-32, 32:-32]
    cover = frame[..., 3].astype(np.float32)
    size = MEDAL_W, MEDAL_H
    colour = cv2.resize(colour, size, interpolation=cv2.INTER_AREA)
    cover = np.clip(cv2.resize(cover, size, interpolation=cv2.INTER_CUBIC) * 1.3 - 38, 0, 255)
    return u8(np.hstack([colour, np.repeat(cover[..., None], 3, 2)]).round())


def shade(img, cx, cy, w, h, amount):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img *= (1 - amount * np.exp(-((((xx - cx) / w) ** 2 + ((yy - cy) / h) ** 2) ** 1.5)))[..., None]


def draw_completed():
    screens.rng = np.random.default_rng(11)
    img = screens.bg.copy()
    shade(img, CX, 540, 620, 90, 0.4)
    return screens.finish(img)


def draw_failed(hot):
    screens.rng = np.random.default_rng(11)
    img = screens.bg.copy()
    shade(img, CX, 536, 640, 70, 0.4)
    # The end of the emblem's ribbon, which was under the bar of the button.
    x = np.arange(872, 1049)
    line = np.stack([x, 873 - 6 * ((x - CX) / 88) ** 2], 1)
    ink = np.zeros((H, W), np.uint8)
    cv2.polylines(ink, [np.int32(line * 16)], False, 255, 2, cv2.LINE_AA, 4)
    screens.over(img, cv2.GaussianBlur(ink, (0, 0), 0.8).astype(np.float32) / 255, 0, 0, (52, 70, 80), 0.8)
    screens.plate(img, *CONTINUE, "CONTINUE", hot)
    return screens.finish(img)


def draw_results():
    screens.rng = np.random.default_rng(11)
    img = screens.bg.copy()
    shade(img, CX, 38, 460, 44, 0.45)
    # Its shadow would start above the picture.
    room = np.pad(img, ((40, 0), (0, 0), (0, 0)), "edge")
    screens.write(room, "MISSION RESULTS", CX, 40 + 38, 40, 4, TITLE)
    img = room[40:].copy()
    for i, text in enumerate(ROWS):
        colour = (236, 176, 112) if text == "MERIT:" else CREAM
        screens.left(img, text, ROW_X, ROW_Y + ROW_H * i, cap=21, rgb=colour)
    for text, y in FACTS:
        screens.left(img, text, FACT_X[0], y, cap=23)
    return screens.finish(img)


def draw_award():
    screens.rng = np.random.default_rng(11)
    img = screens.bg.copy()
    shade(img, CX, 104, 640, 70, 0.4)
    shade(img, CX, 459, 720, 170, 0.45)
    screens.write(img, "CONGRATULATIONS!", CX, 104, 62, 6, TITLE)
    for text, y in AWARD:
        screens.write(img, text, CX, y, 36, 3, CREAM)
    return screens.finish(img)


def build(root, frames, wide, upscale):
    """`wide` is the 16:9 paper before upscaling. Replaces the background in `screens`."""
    j = lambda a: ",".join(map(str, a))
    bgr = {key: frame[..., :3] for key, frame in frames.items()}

    def write(name, widened, draw, size, text):
        screens.set_background(*upscale(widened))
        out = Path(root, name)
        out.mkdir()
        # A click anywhere goes on: there is nothing to light up.
        head = players.layout((W, H), [], size).replace("\n\n[text]", "\nanywhere=1\n\n[text]")
        players.write_files(out, [draw()], head + text)
        return out

    write(
        "completed",
        widen_completed(bgr["INTENDENCIA_PLUS", 0]),
        draw_completed,
        84,
        f"\n[notice]\nrect={j((200, 470, W - 200, 610))}\n",
    )
    screens.set_background(*upscale(widen_failed(bgr["INTENDENCIA", 0])))
    screens.paper = cv2.resize(wide, (W, H), interpolation=cv2.INTER_CUBIC).astype(
        np.float32
    )  # for the lit button
    out = Path(root, "failed")
    out.mkdir()
    cx, cy, w, h = CONTINUE
    head = players.layout((W, H), [((cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2), CONTINUE_FROM)], 60)
    players.write_files(
        out,
        [draw_failed(hot) for hot in (False, True)],
        head + f"\n[notice]\nrect={j((260, 456, W - 260, 616))}\n",
    )

    text = f"\n[results]\nrows={ROW_Y},{ROW_H}\nmedals={MEDAL_X},{MEDAL_STEP}\nmedal={MEDAL_W},{MEDAL_H}\n"
    for key, (_, y) in zip(("time", "difficulty", "loaded", "key"), FACTS):
        text += f"{key}={j((FACT_X[0], y + 24, FACT_X[1], y + 74))}\n"
    text += f"promotion={j(PROMOTION)}\n"
    out = write("results", widen_results(bgr["SCORE", 0], wide), draw_results, 36, text)
    screens.save(out / "medal.bmp", medal(frames["SCORE", 3], upscale))
    write("congratulations", widen_award(bgr["SCORE", 1], wide), draw_award, 36, "")
