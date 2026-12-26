"""HD Missions screen: the map stretched to 16:9, with room for long mission names."""

from pathlib import Path

import cv2
import numpy as np

import background
import players
import screens
from background import u8
from players import smooth
from screens import CREAM

RANKS = 10
SOURCES = {  # as in background.py
    ("MISSIONS", 0): "f448e4c4ce07a0bfe556d0fa19ce14fdcb26138b79098fbfe878989c16b23471",
    ("CONDEC", 1): "06c7a219886200488d8215315f136b0a076958b2bee8030e16414e1e646d2555",  # a medal
    ("MISSIONS", 16): "78391ebd6805ea947cebebc40517483834881efcbc09ca54789a7e8f60eae0d9",  # the insignias
    ("MISSIONS", 17): "69db2d9bf9cfc151c64daa92629bc756d6b40b8fa7141af4a13a0998c9171a58",
    ("MISSIONS", 18): "25a21afe81dae94151f3496c38b70efa0a28ea0dbe46253165aaf29b05ef4398",
    ("MISSIONS", 19): "42bf4d0de26b51e08c42e59d87cd66e0e147452ebfb16cd8f6740909f90897a2",
    ("MISSIONS", 20): "14eeb40c514ed6e46b516c81fe2bf1be53ea8f4cbfddcac6808a205a98aae5bd",
    ("MISSIONS", 21): "b62064cc3fbe247ca8ecc6ede0682506fbc7fc9d3fc9485c23c526af702c3407",
    ("MISSIONS", 22): "edc6ad5587405950f63886682b4ed2bc3141926f28049532bd83a0714c6fef26",
    ("MISSIONS", 23): "1b5c5d47594a4d7ca6209ceceba1dbe35b8f8e70fc00d5440c2bbb61ff473854",
    ("MISSIONS", 24): "b90bfdb9a23caf461e364a345682c7794d218e7bb73f66ec10c6464bb5726578",
    ("MISSIONS", 25): "b9147a0a40c73da19fab12dd8eb10689f6690f18af36394382c80e1b1ffd10d6",
}
SHAPES = {("CONDEC", 1): (183, 91)} | {("MISSIONS", 16 + i): (49, 175) for i in range(RANKS)}
W, H, CX = 1920, 1080, 960
WIDE = 854  # columns of the 16:9 picture before upscaling
LIST = 72, 198, 1850, 666  # nine rows, like the game's list
NAME_X, ROW_H, STRIP_H, FONT_SIZE = 90, 52, 46, 40
BAR_W = players.BAR_W
SAVED, KEYED = (200, 690, 720, 758), (1060, 690, 1720, 758)
KEYED_X = 1100
START = CX, 1027, 412, 104
LEVELS = ("NORMAL", 872, 392), ("HARD", 927, 417), ("VERY HARD", 982, 442)  # y here and in the game
LEVEL_X = 64, 570
PLAYER = 690, 850, 1190, 898
RANK_X = 1539  # centre of the panel, for the rank's name, its insignia and the medals
RANK_NAME = 1236, 850, 1842, 898
RANK_W, RANK_H, RANK_Y = 358, 100, 896
MEDALS = RANK_X, 1036, 300, 76
MEDAL_W, MEDAL_H = 33, 38


def remove(src):
    """Take away the title with its shadow copies, and the scroll bar"""
    closed = cv2.morphologyEx(u8(src), cv2.MORPH_CLOSE, np.ones((17, 17)))
    closed = cv2.GaussianBlur(closed, (0, 0), 2).astype(np.float32)
    k = np.zeros((480, 640), np.float32)
    k[16:73, 92:345] = k[38:73, 340:522] = 1
    k = cv2.GaussianBlur(k, (0, 0), 4)[..., None] * 0.85
    src = src * (1 - k) + np.minimum(closed, src + 80) * k
    hole = np.zeros((480, 640), np.uint8)
    hole[86:296, 587:611] = 255
    return cv2.inpaint(u8(src), hole, 4, cv2.INPAINT_TELEA).astype(np.float32)


def stretch(src, knots):
    """Widen the picture. `knots`: columns of `src` and where they go"""
    a, b = zip(*knots)
    columns = np.interp(np.arange(WIDE), b, a).astype(np.float32)
    rows = np.arange(480, dtype=np.float32)[:, None]
    return cv2.remap(
        src,
        np.repeat(columns[None], 480, 0),
        np.repeat(rows, WIDE, 1),
        cv2.INTER_CUBIC,
        None,
        cv2.BORDER_REPLICATE,
    )


def edge(out, src, rows, to, piece):
    """Repeat a plain piece of a panel's edge, which stretching would smear"""
    p, w = src[rows[0] : rows[1], piece[0] : piece[1]], to[1] - to[0]
    p = np.hstack([p, p[:, ::-1]] * (w // (2 * p.shape[1]) + 1))[:, :w]
    k = np.clip(np.minimum(np.arange(w), np.arange(w)[::-1]) / 6, 0, 1)[None, :, None]
    r = out[rows[0] : rows[1], to[0] : to[1]]
    r[:] = r * (1 - k) + p * k


def widen(picture, paper):
    """The 16:9 screen without what is drawn anew: title, boxes, buttons and scroll bar"""
    src, paper = remove(background.descan(picture)), paper.astype(np.float32)
    upper = stretch(src, [(0, 0), (150, 150), (400, 614), (640, WIDE)])
    for rows in ((73, 87), (295, 312)):
        edge(upper, src, rows, (110, 740), (120, 520))
    knots = [(0, 0), (62, 62), (170, 223), (282, 335), (417, 524), (480, 587), (486, 700), (640, WIDE)]
    lower = stretch(src, knots)
    for rows, to, piece in (
        ((358, 374), (62, 223), (66, 166)),
        ((452, 470), (62, 223), (66, 166)),
        ((358, 374), (335, 790), (290, 570)),
        ((405, 419), (335, 524), (300, 410)),
        ((452, 472), (575, 790), (66, 166)),
    ):
        edge(lower, src, rows, to, piece)
    x, y = np.arange(WIDE, dtype=np.float32)[None], np.arange(480, dtype=np.float32)[:, None]
    k = smooth((y - 340) / 14)[..., None]
    out = upper * (1 - k) + lower * k

    # Plain paper where the hanging boxes, START GAME and the medals' seal were.
    grain = np.where(y[..., None] < 240, paper, paper[::-1]) - paper.mean((0, 1))
    boxes = smooth((y - 309) / 3) * smooth((345 - y) / 8) * smooth((x - 40) / 20) * smooth((815 - x) / 20)
    start = smooth((y - 424) / 8) * smooth((x - 284) / 8) * smooth((526 - x) / 6)
    medals = smooth((y - 471) / 3) * smooth((x - 560) / 12) * smooth((800 - x) / 12)
    k = np.maximum(np.maximum(boxes, start), medals)[..., None]
    out = out * (1 - k) + (grain * 0.9 + src[340:356, 20:620].mean((0, 1))) * k

    # The girders go on to the ornament at the left, at their own width.
    noise = np.random.default_rng(5).standard_normal((480, WIDE)).astype(np.float32)
    noise = cv2.GaussianBlur(noise, (0, 0), 7)
    noise *= 4 / noise.std()
    piece = src[:, 378:538]
    band = np.hstack([piece, piece[:, ::-1], piece, src[:, 378:]])[:, -WIDE:]
    band = np.pad(band, ((0, 0), (WIDE - band.shape[1], 0), (0, 0)), "edge")
    k = (smooth((x - 120 + noise) / 40) * smooth((40 - y + noise * 0.3) / 4))[..., None]
    out = out * (1 - k) + band * k
    # Below them, plain sky where the title's shadow copies were.
    sky = src[44:68, 526:566].mean((0, 1))
    k = smooth((y - 36 + noise * 0.3) / 6) * smooth((74 - y) / 3)
    k = (k * smooth((x - 120 + noise) / 40) * smooth((762 - x + noise) / 40))[..., None]
    out = out * (1 - k) + (grain * 0.7 + sky) * k
    return u8(rank_panel(out, src, x, y))


def rank_panel(out, src, x, y):
    """Its inside: a piece of the map, the lighter band of the rank's name and the emblem"""
    tone = src[404:444, 440:510].mean((0, 1))
    x0, x1, y0, y1 = 536, 834, 373, 452
    piece = src[212 : 212 + y1 - y0, 236 : 236 + x1 - x0]
    inside = np.zeros_like(out)
    inside[y0:y1, x0:x1] = (piece - cv2.GaussianBlur(piece, (0, 0), 25)) * 1.15 + tone
    inside *= 1 + 0.42 * (smooth((y - 376) / 2) * smooth((400 - y) / 2))[..., None]
    # The emblem stays as in the original, as far from the right edge.
    shift = WIDE - 640
    k = smooth((x - 500 - shift) / 16)[..., None]
    inside[:, shift:] = inside[:, shift:] * (1 - k[:, shift:]) + src * k[:, shift:]
    k = smooth((y - 374) / 3) * smooth((x - 539) / 3) * smooth((829 - x) / 3)
    # Around the frame's rounded corners at the foot.
    corner = np.minimum(np.hypot(x - 551, y - 438), 1e9)
    k = k * smooth((451 - y) / 3) * np.where((x < 551) & (y > 438), smooth((13 - corner) / 2), 1)
    corner = np.hypot(x - 817, y - 438)
    k = (k * np.where((x > 817) & (y > 438), smooth((13 - corner) / 2), 1))[..., None]
    return out * (1 - k) + inside * k


def blend(predictions):
    return predictions[0].astype(np.float32) * 0.6 + predictions[1].astype(np.float32) * 0.4


def medal(frame, upscale):
    """The star of a medal, without its ribbon: colour and coverage"""
    big = blend(upscale(frame))
    cover = (frame.max(2) > 8).astype(np.float32)[79:183]
    cover[:6, :37] = cover[:6, 50:] = 0  # the ring
    size = MEDAL_W, MEDAL_H
    return [cv2.resize(m, size, interpolation=cv2.INTER_AREA) for m in (big[79 * 4 : 183 * 4], cover)]


def insignias(picture, frames, upscale):
    """Colour and coverage of each one, centred; plain ones over lit ones"""
    panel = picture[401:450, 437:612].astype(np.int32)
    plain, lit = [], []
    for i in range(RANKS):
        frame = frames["MISSIONS", 16 + i]
        big = blend(upscale(np.pad(frame, ((8, 8), (8, 8), (0, 0)), "reflect")))[32:-32, 32:-32]
        big = cv2.resize(big, (RANK_W, RANK_H), interpolation=cv2.INTER_AREA)
        # The frames bring the panel along: keep what differs from it.
        inside = (np.abs(frame - panel).max(2) > 11).astype(np.uint8)
        inside = cv2.morphologyEx(inside, cv2.MORPH_CLOSE, np.ones((3, 3)))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(inside)
        keep = [n for n in range(1, count) if stats[n, cv2.CC_STAT_AREA] > 30]
        cover = np.isin(labels, keep).astype(np.float32)
        cover = np.clip(cv2.resize(cover, (RANK_W, RANK_H), interpolation=cv2.INTER_CUBIC) * 1.6 - 0.4, 0, 1)
        used = np.where(cover.max(0) > 0.5)[0]
        shift = (RANK_W - 1 - used[0] - used[-1]) // 2
        big, cover = np.roll(big, shift, 1), np.roll(cover, shift, 1) * 255
        cover = np.repeat(cover[..., None], 3, 2)
        plain.append(np.hstack([big, cover]))
        lit.append(np.hstack([big * 1.6 + 16, cover]))
    return u8(np.vstack(plain + lit).round())


def hanging(img, x0, y0, x1, y1):
    """A box fixed under the list's frame"""
    screens.soft_shadow(img, x0, y0, x1, y1, 6, 0.5)
    screens.rect(img, x0, y0, x1, y1, (18, 24, 27), 0.8)
    for i, colour in enumerate(((64, 92, 110), (40, 58, 70))):
        path = np.array([(x0 + i, y0), (x0 + i, y1 - i), (x1 - i, y1 - i), (x1 - i, y0)])
        cv2.polylines(img, [path], False, colour, 1)
    img[y0 : y0 + 10, x0:x1] *= np.linspace(0.45, 1, 10)[:, None, None]


def button(img, box, text, cap, hot, paper):
    x0, y0, x1, y1 = box
    centre = (x0 + x1) // 2, (y0 + y1) // 2 + (3 if cap > 26 else 0)
    if hot:
        img[y0:y1, x0:x1] = players.strip(paper, x1 - x0, y1 - y0, (116, 146, 160))
        screens.write(img, text, *centre, cap, 2, (26, 20, 14), dark=True)
    else:
        screens.write(img, text, *centre, cap, 2, CREAM)


def level_box(y):
    return LEVEL_X[0], y - STRIP_H // 2, LEVEL_X[1], y + STRIP_H // 2


def draw(hot, paper, star):
    screens.rng = np.random.default_rng(11)
    img = screens.bg.copy()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img *= (1 - 0.45 * np.exp(-((((xx - CX) / 420) ** 2 + ((yy - 96) / 52) ** 2) ** 1.5)))[..., None]
    screens.write(img, "MISSIONS", CX, 97, 54, 5, (236, 220, 198))
    screens.rect(img, 58, 194, 1856, 670, (16, 21, 24), 0.3)
    hanging(img, *SAVED)
    hanging(img, *KEYED)
    x0, y0, x1, y1 = SAVED
    button(img, (x0 + 6, y0 + 10, x1 - 6, y1 - 6), "SAVED GAMES", 27, hot, paper)
    screens.left(img, "KEYED MISSION:", KEYED_X, 727, cap=27)
    for text, y, _ in LEVELS:
        button(img, level_box(y), text, 26, hot, paper)
    cx, cy, _, _ = MEDALS
    screens.plate(img, *MEDALS, "", hot)
    screens.write(img, "MEDALS", cx + 24, cy, 22, 2, (26, 20, 14) if hot else CREAM, dark=hot)
    colour, cover = star
    screens.over(img, cover, cx - 103, cy - cover.shape[0] // 2, u8(colour * (1.25 if hot else 1.1)))
    screens.plate(img, *START, "START GAME", hot)
    return screens.finish(img)


def build(root, frames, wide, upscale):
    """`wide` is the 16:9 paper before upscaling. Replaces the background in `screens`."""
    j = lambda a: ",".join(map(str, a))
    picture = frames["MISSIONS", 0]
    screens.set_background(*upscale(wide))
    paper = screens.bg
    star = medal(frames["CONDEC", 1], upscale)
    ranks = insignias(picture, frames, upscale)
    screens.set_background(*upscale(widen(picture, wide)))
    screens.paper = paper
    cx, cy, w, h = START
    top = MEDALS[1] - MEDALS[3] // 2
    controls = [
        ((cx - w // 2, cy - h // 2, cx + w // 2, H), (318, 460)),
        (SAVED, (147, 322)),
        *((level_box(y), (118, source)) for _, y, source in LEVELS),
        ((RANK_X - MEDALS[2] // 2, top, RANK_X + MEDALS[2] // 2, H), (523, 465)),
        ((RANK_X - 150, RANK_Y, RANK_X + 150, top), (524, 430)),
    ]
    text = players.layout((W, H), controls, FONT_SIZE)
    text += f"\n[list]\nrect={j(LIST)}\nname={NAME_X}\nnumber={LIST[2]}\n"
    row_w = LIST[2] - LIST[0] - BAR_W
    text += f"row={row_w},{STRIP_H}\n\n[scroll]\nrect={LIST[2] - BAR_W},{j(LIST[1:])}\n"
    # The controls the game changes: the difficulties start at `level`; `rank` opens the results.
    text += f"\n[missions]\nlevel=2\nrank=6\nplayer={j(PLAYER)}\nrankname={j(RANK_NAME)}\n"
    text += f"insignia={RANK_X - RANK_W // 2},{RANK_Y},{RANK_X + RANK_W // 2},{RANK_Y + RANK_H}\n"
    end = screens.textw("KEYED MISSION:", 27, 2)
    text += f"key={KEYED_X + end[1] - end[0] + 20},{KEYED[1] + 13},{KEYED[2] - 10},{KEYED[3] - 3}\n"
    out = Path(root, "missions")
    out.mkdir()
    text += screens.write_thumb(out, upright=True)
    half = players.strip(paper, (row_w + 1) // 2, STRIP_H, (98, 124, 137))
    screens.save(out / "row.bmp", u8(np.hstack([half, half[:, ::-1]])[:, :row_w]))
    bar = [players.scroll_bar(hot, LIST[3] - LIST[1]) for hot in (False, True)]
    screens.save(out / "bar.bmp", u8(np.vstack(bar).round()))
    screens.save(out / "ranks.bmp", ranks)
    players.write_files(out, [draw(hot, paper, star) for hot in (False, True)], text)
