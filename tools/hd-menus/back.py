"""BACK button that ModernPatch draws over the screens that the game only leaves with Esc."""

from pathlib import Path

import numpy as np

import screens

BOX = 28, 18, 228, 94  # the same on every screen
PAD = 16  # for the shadow


def draw(hot):
    """Colour | coverage, from the button over black and over white"""
    x0, y0, x1, y1 = BOX
    over = []
    for ground in (0, 255):
        screens.rng = np.random.default_rng(11)
        img = np.full((screens.H, screens.W, 3), ground, np.float32)
        screens.plate(img, (x0 + x1) // 2, (y0 + y1) // 2, x1 - x0, y1 - y0, "BACK", hot, strip=32)
        over.append(img[y0 - PAD : y1 + PAD, x0 - PAD : x1 + PAD])
    cover = np.clip(1 - (over[1] - over[0]).mean(2, keepdims=True) / 255, 0, 1)
    colour = np.clip(over[0] / np.maximum(cover, 1e-3), 0, 255)
    return np.hstack([colour, np.repeat(cover * 255, 3, 2)]).round().astype(np.uint8)


def build(root):
    """Uses the paper in `screens`."""
    out = Path(root, "back")
    out.mkdir()
    screens.save(out / "back.bmp", np.vstack([draw(False), draw(True)]))
    text = f"[back]\nbox={','.join(map(str, BOX))}\npad={PAD}\n"
    Path(out, "layout.ini").write_text(text, encoding="ascii")
