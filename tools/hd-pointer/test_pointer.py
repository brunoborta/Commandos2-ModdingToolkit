"""python tools/hd-pointer/test_pointer.py"""

import struct

import cv2
import numpy as np
import pointer

# a gallery with one picture of 4x2: colour, two empty pixels, colour; then an empty row
block = struct.pack("<3I", 0, 0, 8) + bytes([0, 1, 7, 0, 0, 2, 1, 7]) + bytes([4])
palette = bytearray(768)
palette[21:24] = 10, 20, 30
data = struct.pack("<4s5I", b"GFRL", 100, 1, 1, 64, 44)
data += b"Flecha".ljust(32, b"\0") + struct.pack("<6I2i", 768, len(block), 0, 2, 4, 2, 2, -1)
data += bytes(32) + struct.pack("<3I", 0, 0, 0) + bytes(palette) + block
(frame,) = pointer.frames(data)
assert (frame.name, frame.x, frame.y) == ("Flecha", 2, -1)
assert frame.bgra[0].tolist() == [[30, 20, 10, 255], [0] * 4, [0] * 4, [30, 20, 10, 255]] and not frame.bgra[1].any()


def square(colour, name="Flecha"):
    bgra = np.zeros((24, 20, 4), np.uint8)
    bgra[8:16, 6:14] = *colour, 255
    return pointer.Frame(name, bgra, 3, 4)


found = [square((40, 90, 200)), square((255, 0, 255)), square((40, 90, 200)), square((9, 9, 9), "ContornoLupa")]
assert [f.drawn() for f in found] == [True, False, True, False]
pictures = pointer.enlarge(found, lambda parts: [cv2.resize(p, None, fx=4, fy=4, interpolation=cv2.INTER_LINEAR) for p in parts])
large = pictures[0]
assert pictures[2] is large and pictures[1] is None and pictures[3] is None
assert large.shape == (96, 80, 4) and large[48, 40].tolist() == [40, 90, 200, 255] and not large[4, 4].any()
assert (large[..., :3].max(2) <= large[..., 3]).all()  # premultiplied

file = pointer.pack(found, pictures)
assert struct.unpack_from("<4s3I", file) == (b"C2HP", 1, 4, 4)
entries = [struct.unpack_from("<2I2iI", file, 16 + 20 * i) for i in range(4)]
assert entries[0] == (20, 24, 3, 4, 96) == entries[2] and entries[1][4] == entries[3][4] == 0
assert len(file) == 96 + large.nbytes and file[96:] == large.tobytes()
print("pointer: all checks passed")
