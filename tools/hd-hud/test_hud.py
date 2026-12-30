"""python tools/hd-hud/test_hud.py"""

import struct

import cv2
import hud
import numpy as np
import text

# a gallery with one picture of 4x2: half, solid, half, clear; then an empty row
block = struct.pack("<3I", 0, 0, 8) + bytes([0, 1, 7, 1, 7, 1, 7, 1]) + bytes([4])
palette = bytearray(768)
palette[21:24] = 10, 20, 30
data = struct.pack("<4s5I", b"GFRL", 100, 1, 1, 64, 44)
data += b"Boton".ljust(32, b"\0") + struct.pack("<6I2i", 768, len(block), 0, 2, 4, 2, 2, -1)
data += bytes(32) + struct.pack("<3I", 0, 0, 0) + bytes(palette) + block
(frame,) = hud.frames("DATA/INTERFAZ/X.GRL", data)
assert (frame.name, frame.x, frame.y) == ("Boton", 2, -1)
assert frame.bgra[0].tolist() == [[30, 20, 10, 128], [30, 20, 10, 255], [30, 20, 10, 128], [0] * 4] and not frame.bgra[1].any()


def square(colour, gallery="DATA/INTERFAZ/BOTONES.GRL", name="Boton"):
    bgra = np.zeros((24, 20, 4), np.uint8)
    bgra[8:16, 6:14] = *colour, 255
    return hud.Frame(gallery, name, bgra, 3, 4)


found = [square((40, 90, 200)), square((40, 90, 200)), square((100, 100, 100), "DATA/INTERFAZ/COMANDO.GRL")]
assert not square((255, 0, 255)).drawn() and not square((9, 9, 9), name="ContornoLupa").drawn() and found[0].drawn()
darkened = square((40, 90, 200)).bgra
darkened[7, 6:14] = 20, 45, 100, hud.HALF
assert hud.fringe(darkened)[7, 6:14].all() and hud.fringe(darkened).sum() == 8
assert abs(hud.colours_of(darkened)[7 + hud.MARGIN, 10 + hud.MARGIN].astype(int) - [40, 90, 200]).max() <= 2


def sharp(parts):
    return [cv2.resize(p, None, fx=4, fy=4, interpolation=cv2.INTER_LINEAR) for p in parts]


pictures = hud.enlarge(found, sharp, lambda parts: [np.full_like(p, 200) for p in sharp(parts)])
large = pictures[0]
assert pictures[1] is large and large.shape == (72, 60, 4)
assert large[36, 30].tolist() == [40, 90, 200, 255] and not large[3, 3].any()
assert (large[..., :3].max(2) <= large[..., 3]).all()  # premultiplied
assert pictures[2][36, 30].tolist() == [150, 150, 150, 255]  # a face: both models

file = hud.pack(found, pictures)
assert struct.unpack_from("<4s3I", file) == (b"C2HH", 1, 2, 3)
w, h, x, y, own, at = struct.unpack_from("<2I2i2I", file, 16)
assert (w, h, x, y, own, at) == (20, 24, 3, 4, 64, 64 + 20 * 24 * 4)
assert file[own:at] == found[0].bgra.tobytes() and file[at : at + large.nbytes] == large.tobytes()

# a font of the game with an H of 5x7 in a box of 6x9, and an empty letter
letter = np.zeros((9, 6), np.uint8)
letter[1:8, [0, 1, 3, 4]] = letter[4, :5] = 2
pixels = letter.tobytes() + bytes(2 * 9)
font = struct.pack("<I", len(pixels)) + b"H ".ljust(256, b"\0") + struct.pack("<3I", 0, 1, 9)
font += struct.pack("<8i2I", 6, 9, 8, 1, 2, 9, 8, 1, 0, letter.size) + pixels
wanted = text.letters(font)
assert [code for code, _ in wanted] == [72, 32] and (wanted[0][1] * 2 == letter).all() and not wanted[1][1].any()
text.read_pck = lambda path, names: [font for _ in names]
file = text.build(text.FOLDER)
assert struct.unpack_from("<4s4I", file) == (b"C2HT", 1, len(text.FONTS), text.SCALE, text.MARGIN)
glyphs = 20 + 8 * len(text.FONTS)
for i in range(len(text.FONTS)):
    assert struct.unpack_from("<I", file, 20 + 8 * i)[0] == 2
    w, h, at = struct.unpack_from("<3I", file, glyphs + 24 * i)
    shape = (9 + 2 * text.MARGIN) * text.SCALE, (6 + 2 * text.MARGIN) * text.SCALE
    cover = np.frombuffer(file, np.uint8, shape[0] * shape[1], at).reshape(shape)
    rows, columns = np.nonzero(cover.max(1) > 99)[0], np.nonzero(cover.max(0) > 99)[0]
    assert (w, h) == (6, 9) and abs(rows[[0, -1]] - [18, 59]).max() <= 2  # as high and in the same place
    assert abs(columns[[0, -1]].mean() - 26.5) <= 2
assert struct.unpack_from("<I", file, glyphs + 24 * (len(text.FONTS) - 1) + 20)[0] < len(file)

# a font whose small letters are capitals
g = np.zeros((9, 8), np.uint8)
g[1:8, 1:7] = 2
capital, small = [text.written(str(text.FOLDER / "Anton-Regular.ttf"), [(72, letter / 2), (71, g / 2), (103, own / 2)], (0.6, 1.5))[1:] for own in (g, g[:, :7])]
assert (capital[0] == capital[1]).all() and not np.array_equal(small[0][:, : small[1].shape[1]], small[1])
print("hud: all checks passed")
