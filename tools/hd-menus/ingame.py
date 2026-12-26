"""HD screens of the menu opened with Esc in a mission. Its Sound Options and Load Game are the main menu's."""

from pathlib import Path

import players
import screens
from screens import CX

ROWS = [  # y here and in the game
    ("EXIT GAME", 304, 129),
    ("QUICKLOAD", 388, 170),
    ("QUICKSAVE", 472, 209),
    ("RESTART", 556, 249),
    ("LOAD GAME", 640, 289),
    ("SAVE GAME", 724, 329),
    ("OPTIONS", 864, 409),
]
OPTIONS = [("SOUND OPTIONS", 502, 194), ("GAME OPTIONS", 586, 254)]
GAME = [
    ("DISPLAY SOUND AREA", 480, (342, 209, 194, 68), 0xD0, screens.RX + 122, "onoff", 2, 0),
    ("TOOLTIPS", 560, (342, 249, 194, 68), 0xCC, screens.RX + 122, "onoff", 2, 1),
]


def write(root, name, pictures, text):
    out = Path(root, name)
    out.mkdir(exist_ok=True)
    players.write_files(out, pictures, text)


def build(root):
    """Needs the plain paper as the background in `screens`."""
    row = lambda y, source: ((CX - 335, y - 25, CX + 335, y + 25), (320, source))
    size = screens.W, screens.H
    lines = [(t, y) for t, y, _ in ROWS]
    pictures = [screens.menu("IN GAME MENU", hot, lines) for hot in (False, True)]
    write(root, "ingame", pictures, players.layout(size, [row(y, s) for _, y, s in ROWS], 27))

    lines = [(t, y) for t, y, _ in OPTIONS]
    pictures = [screens.menu("OPTIONS MENU", hot, lines, 399) for hot in (False, True)]
    controls = [((714, 377, 758, 421), (202, 138)), ((1162, 377, 1206, 421), (439, 138))]
    controls += [row(y, s) for _, y, s in OPTIONS]
    text = players.layout(size, controls, 27) + "\n[label]\nrect=762,381,1158,417\n"
    write(root, "ingame-options", pictures, text)

    view = ("RIGHT CLICK: ENEMY VIEW", 640, *screens.ENEMY_VIEW[2:])
    picture = screens.finish(screens.sliders("GAME OPTIONS", GAME + [view], 560))
    text = players.layout(size, [], 27) + screens.slider_layout(GAME) + screens.enemy_view_layout(view)
    out = Path(root, "ingame-game")
    out.mkdir()
    write(root, "ingame-game", [picture, picture], text + screens.write_thumb(out))
