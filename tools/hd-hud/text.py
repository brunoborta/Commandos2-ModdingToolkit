"""The letters of the interface, larger: hd/text.bin for ModernPatch (src/hud_text.h).

The letters of the game are 6 to 14 pixels high, too small for a model to enlarge. They are written
again with other fonts, each letter as wide as the game's, so that the texts do not move.
"""

import struct
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "hd-menus")]
from controls import read_pck  # noqa: E402

FOLDER = Path(__file__).parent / "fonts"
# font of the game; fonts to write it with, mixed to get a weight between them; how much a letter may
# be narrowed and widened; how much of what is behind the ink covers
FONTS = [
    ("DATA/FONTS/FONT_8_LIBRETA.FNM", ("CourierPrime-Regular.ttf", "CourierPrime-Bold.ttf"), (0.82, 1.12), 0.94),  # notes of the notebook
    ("DATA/FONTS/FONT_14.FNM", ("Anton-Regular.ttf",), (0.6, 1.5), 1),  # name over the backpack
    ("DATA/FONTS/FONT_8.FNM", ("BarlowCondensed-Bold.ttf",), (0.6, 1.5), 1),  # amounts of the items
    ("DATA/FONTS/FONT_6.FNM", ("BarlowCondensed-Bold.ttf",), (0.6, 1.5), 1),  # keys of the buttons
]
SCALE = 6
MARGIN = 2  # around a letter, in pixels of the game
FINE = 4  # times larger while drawing


def letters(data):
    """[(code, 0 clear / 0.5 / 1 solid)] of an FNM file: size of the pixels, code of each letter (256 bytes),
    three numbers, then width, height, base and space of each letter, where its pixels start, and the pixels"""
    size = struct.unpack_from("<I", data)[0]
    count = (len(data) - size - 272) // 20
    codes, pixels = data[4 : 4 + count], data[272 + 20 * count :]
    found = []
    for i, code in enumerate(codes):
        w, h = struct.unpack_from("<2i", data, 272 + 16 * i)
        at = struct.unpack_from("<I", data, 272 + 16 * count + 4 * i)[0]
        found.append((code, np.frombuffer(pixels, np.uint8, w * h, at).reshape(h, w) / 2))
    return found


def written(path, wanted, widths):
    """The letters in a font, as high as the capitals of the game's and in the place of each of them"""
    game = dict(wanted)
    capital = np.nonzero(game[ord("H")].max(1) > 0.4)[0]
    k = SCALE * FINE
    top, base = capital[0] * k, (capital[-1] + 1) * k
    size = 1000 * (base - top) / -ImageFont.truetype(path, 1000).getbbox("H", anchor="ls")[1]
    font = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)  # the other needs a DLL that few have
    out = []
    for code, own in wanted:
        h, w = own.shape
        canvas = Image.new("L", ((w + 2 * MARGIN) * k, (h + 2 * MARGIN) * k))
        columns = np.nonzero(own.max(0) > 0.2)[0]
        text = bytes([code]).decode("cp1252", "replace")
        upper = text.upper().encode("cp1252", "ignore")
        if len(upper) == 1 and np.array_equal(own, game.get(upper[0])):  # a font of capitals only
            text = text.upper()
        left, _, right, _ = font.getbbox(text, anchor="ls")
        if len(columns) and right > left:
            letter = Image.new("L", (int(right - left) + 8, canvas.height))
            ImageDraw.Draw(letter).text((4 - left, MARGIN * k + base), text, 255, font, anchor="ls")
            width = np.clip((columns[-1] - columns[0] + 1) * k / (right - left), *widths)
            letter = letter.resize((max(1, int(letter.width * width)), letter.height))
            centre = (columns[0] + columns[-1] + 1) / 2 * k + MARGIN * k
            canvas.paste(letter, (int(centre - letter.width / 2), 0))
        out.append(cv2.resize(np.asarray(canvas, np.float32), None, fx=1 / FINE, fy=1 / FINE, interpolation=cv2.INTER_AREA))
    return out


def enlarged(own):
    """The letter of the game with smooth edges, where the font cannot be used"""
    large = cv2.resize(np.pad(own, MARGIN).astype(np.float32), None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC)
    large = cv2.GaussianBlur(large, (0, 0), SCALE * 0.42)
    return np.clip((large - 0.4) * 4.5 + 0.5, 0, 1) * 255


def likeness(own, new):
    small = cv2.resize(new, None, fx=1 / SCALE, fy=1 / SCALE, interpolation=cv2.INTER_AREA)
    own = np.pad(own, MARGIN)
    return np.corrcoef(own.ravel(), small.ravel())[0, 1] if own.any() and small.any() else 0


def drawn(wanted, fonts, widths):
    out = [sum(same) / len(fonts) for same in zip(*(written(str(FOLDER / name), wanted, widths) for name in fonts))]
    # another alphabet in the codes from 128 on (a translated game): keep its letters
    upper = [i for i, (code, own) in enumerate(wanted) if code >= 0xC0 and own.any()]
    if upper and np.median([likeness(wanted[i][1], out[i]) for i in upper]) < 0.58:
        for i, (code, own) in enumerate(wanted):
            if code >= 0x80:
                out[i] = enlarged(own)
    return out


def build(game):
    head, glyphs, body = b"", [], []
    for data, (_, fonts, widths, ink) in zip(read_pck(game / "DATA.PCK", [f[0] for f in FONTS]), FONTS):
        wanted = letters(bytes(data))
        known = 2166136261  # FNV-1a of the game's pixels, to know the font by
        for (_, own), new in zip(wanted, drawn(wanted, fonts, widths)):
            for value in (own * 2).astype(np.uint8).tobytes():
                known = (known ^ value) * 16777619 & 0xFFFFFFFF
            glyphs.append(own.shape[::-1])
            body.append((new * ink).round().clip(0, 255).astype(np.uint8).tobytes())
        head += struct.pack("<2I", len(wanted), known)
    head = struct.pack("<4s4I", b"C2HT", 1, len(FONTS), SCALE, MARGIN) + head
    at = len(head) + 12 * len(glyphs)
    for (w, h), pixels in zip(glyphs, body):
        head += struct.pack("<3I", w, h, at)
        at += len(pixels)
    return head + b"".join(body)
