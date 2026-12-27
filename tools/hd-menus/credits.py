"""HD credits: the nine pages of the album, on a table that goes on to the right."""

import hashlib
import sys
from pathlib import Path

import cv2
import numpy as np

import controls
import players
import screens
from players import smooth

W, H = 1920, 1080
WIDE = 854  # columns of the 16:9 picture before upscaling
PAGES = 9
DIGEST = "3e195d6f5e1d3dced18635694d17c8bea5091429798a30827d7b753e9758abd2"


def read(pck):
    files = controls.read_pck(pck, [f"DATA/CREDITOS/{i}.JPG" for i in range(PAGES)])
    digest = hashlib.sha256(b"".join(files)).hexdigest()
    if digest != DIGEST:
        sys.exit(f"DATA/CREDITOS differs from the Steam version ({digest}); nothing was built")
    return [cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) for data in files]


def widen(page, table):
    """More of the table at the right, which puts the album's right page in the middle.
    `table` is the last page, with nothing over that side."""
    more = table[:, 640 - (WIDE - 640) :][:, ::-1].astype(np.float32)
    # The papers that reached the edge end there: give them a shadow.
    cut = np.abs(page[:, 634:].astype(np.float32) - table[:, 634:]).mean((1, 2))
    cut = cv2.GaussianBlur(smooth((cut - 18) / 20)[:, None], (1, 0), sigmaX=0.1, sigmaY=4)
    x = np.arange(WIDE - 640, dtype=np.float32)[None]
    more *= (1 - 0.7 * cut * np.exp(-x / 9))[..., None]
    return np.hstack([page, more.round().astype(np.uint8)])


def build(root, pages, upscale):
    """Replaces the background in `screens`."""
    # A click anywhere turns the page.
    text = players.layout((W, H), []).replace("\n\n[text]", "\nanywhere=1\n\n[text]")
    for i, page in enumerate(pages):
        screens.set_background(*upscale(widen(page, pages[-1])))
        out = Path(root, f"credits-{i}")
        out.mkdir()
        players.write_files(out, [screens.finish(screens.bg.copy())], text)
