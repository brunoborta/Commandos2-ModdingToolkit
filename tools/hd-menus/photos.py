"""HD desk with the torn photo of each mission, whose pieces the player finds."""

import hashlib
import struct
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

import background
import controls
import missions
import players
import screens
from background import u8

# Gallery of the photo -> the mission's file, which says where each piece goes.
PHOTOS = {
    "BU": "BU/BU",
    "CZ": "CZ/CZ",
    "HL": "HL/HL",
    "IS": "IS/IS",
    "KW": "KW/KW",
    "PA": "PA/PA",
    "PT": "PT/PT",
    "RY": "RY/RY",
    "SB": "SB/SB",
    "SBNOCTURNA": "SB/SB_NOCTURNA",
}
SOURCES = {("COLECCIONARIO", 0): "76a8691d95fe43e3e4ece10b71007b37e4acea3dec9c944223029d5f3ca5f080"}
DIGESTS = {  # of the pieces and their places
    "BU": "0f464794c2368eba0c8a511ea5b13cdc566d7c6114a4534cab2963fbfaedb624",
    "CZ": "39353cf2eab57bb29ab4191bdd350da1748e85281355811a62980c6c7cf6178d",
    "HL": "1ea36b02146a758369868d624457270ac101591aae7011f78ec72dfdfbd2508a",
    "IS": "7da81fdd69459c5408c0249f8279b9659c411c887606d2c6dd494280b8098e2c",
    "KW": "ae1ca381152884f9a9cce27f7609958fdd52d4ce6afe53546b7454b730dca41a",
    "PA": "1c7654d5f4817c2e951f8c8866d7ad11df80e32f94a64cc0e072d0ce62cff251",
    "PT": "3e45f41c5e25cd9d99115083fd65db17e20d4a5ceb7fd0dca9f970211a4e20b5",
    "RY": "0ea95d6b5938aa286db50eedc308169135cedf6f44cb1573b01ec86a1b454abe",
    "SB": "1e18f48570eefa9dcdda8685bb72479f236ba52d16be9573c188346cfaf06a32",
    "SBNOCTURNA": "3adf813323ddd1d0b5d5174c9028462ea2b20c744f9804cb8a2581ae6420b8e1",
}
FOLDERS = {"COLECCIONARIO": "INTERFAZ"}
W, H = 1920, 1080
SCALE = 2.25  # of the photos, as if the 480 rows filled the screen
PAD = 12  # around a piece while it is enlarged


def read_mission(data, section):
    """One section of a mission's file (BSMB): values of eight bytes, then the tables, their
    entries, the lists, their items and the strings, the keys first"""
    count = struct.unpack_from("<I", data, 4)[0]
    pos = 8 + 8 * count
    arrays = []
    for width in (2, 2, 2, 1):
        n = struct.unpack_from("<I", data, pos)[0]
        arrays.append(np.frombuffer(data, "<u4", n * width, pos + 4).reshape(-1, width).tolist())
        pos += 4 + 4 * n * width
    tables, entries, lists, items = arrays
    keys = pos + 8
    strings = keys + struct.unpack_from("<I", data, pos)[0]

    def text(at):
        return data[at : data.index(b"\0", at)].decode("latin1")

    def table(i):
        n, first = tables[i]
        return {text(keys + key): item for key, item in entries[first : first + n]}

    def value(i):
        kind, number = data[8 + 8 * i : 9 + 8 * i], struct.unpack_from("<I", data, 12 + 8 * i)[0]
        if kind == b"N":
            return struct.unpack_from("<f", data, 12 + 8 * i)[0]
        if kind == b"C":
            return text(strings + number)
        if kind == b"T":
            return {key: value(item) for key, item in table(number).items()}
        if kind == b"I":
            n, first = lists[number]
            return [value(item) for (item,) in items[first : first + n]]
        raise ValueError(f"unknown value {kind}")

    return value(table(0)[section])


def read(cli, pck):
    """The pieces of each photo in the order they are drawn: name, picture and place"""
    files = controls.read_pck(pck, [f"DATA/MISIONES/{name}.MIS" for name in PHOTOS.values()])
    photos = {}
    for gallery, data in zip(PHOTOS, files):
        path = f"DATA/INTERFAZ/COLECCIONARIO{gallery}.GRL"
        listing = subprocess.run(
            [cli, "inspect", pck, path], check=True, stdout=subprocess.PIPE, text=True
        ).stdout
        frames = {}
        for line in listing.splitlines():
            _, index, name, size = line.split("\t")
            frames[name.upper()] = index, tuple(map(int, size.split("x")))
        (page,) = read_mission(data, "COLECCIONARIO")["PAGINAS"]
        pieces, digest = [], hashlib.sha256()
        for piece in page["TROZOS"]:
            name = piece["BITMAP"].upper()
            index, (w, h) = frames[name]
            raw = subprocess.run([cli, "rgba", pck, path, index], check=True, stdout=subprocess.PIPE).stdout
            x, y = map(int, piece["COORDENADAS_PANTALLA"])
            digest.update(f"{name},{x},{y};".encode() + raw)
            rgba = np.frombuffer(raw, np.uint8).reshape(h, w, 4)[..., [2, 1, 0, 3]]
            rows, columns = (np.where(rgba[..., 3].any(axis))[0] for axis in (1, 0))
            y0, y1, x0, x1 = rows[0], rows[-1] + 1, columns[0], columns[-1] + 1
            pieces.append((name, rgba[y0:y1, x0:x1], int(x + x0), int(y + y0)))
        if digest.hexdigest() != DIGESTS.get(gallery):
            sys.exit(f"{path} differs from the Steam version ({digest.hexdigest()}); nothing was built")
        photos[gallery] = pieces
    return photos


def widen_desk(picture):
    """A little closer; the rest of the width comes from the green folder and the map over it"""
    big = cv2.resize(background.descan(picture), None, fx=1.1, fy=1.1, interpolation=cv2.INTER_CUBIC)
    return u8(missions.stretch(big[27:507], [(0, 0), (235, 235), (485, 635), (704, missions.WIDE)]))


def cut(pieces, upscale):
    """Every piece enlarged with its neighbours around it, so that the photo goes on over the tears"""
    x0, y0 = min(p[2] for p in pieces), min(p[3] for p in pieces)
    x1, y1 = (max(p[i] + p[1].shape[k] for p in pieces) for i, k in ((2, 1), (3, 0)))
    # The edge of the paper is white: more of it outside keeps the desk out of the edges.
    whole = np.full((y1 - y0 + 2 * PAD, x1 - x0 + 2 * PAD, 3), 235, np.uint8)

    def paste(sheet, picture, x, y):
        h, w = picture.shape[:2]
        k = picture[..., 3] > 127
        sheet[y - y0 + PAD :, x - x0 + PAD :][:h, :w][k] = picture[..., :3][k]

    for _, picture, x, y in pieces:
        paste(whole, picture, x, y)
    # The middle of the photo in the middle of the screen.
    left, top = W / 2 - (x1 - x0) * SCALE / 2, H / 2 - (y1 - y0) * SCALE / 2
    out = []
    for name, picture, x, y in pieces:
        sheet = whole.copy()
        paste(sheet, picture, x, y)
        h, w = picture.shape[:2]
        around = sheet[y - y0 : y - y0 + h + 2 * PAD, x - x0 : x - x0 + w + 2 * PAD]
        big = missions.blend(upscale(around))
        cover = cv2.resize(
            np.pad(picture[..., 3], PAD).astype(np.float32), None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC
        )
        cover = np.clip((cv2.GaussianBlur(cover, (0, 0), 1.6) - 127.5) * 2 + 127.5, 0, 255)
        # Whole pixels of the screen that hold the piece.
        px, py = left + (x - x0) * SCALE, top + (y - y0) * SCALE
        bx, by = int(px) - 2, int(py) - 2
        bw, bh = int(px + w * SCALE) + 3 - bx, int(py + h * SCALE) + 3 - by
        k = 4 / SCALE
        move = np.float32(
            [[k, 0, (bx + 0.5 - px) * k + PAD * 4 - 0.5], [0, k, (by + 0.5 - py) * k + PAD * 4 - 0.5]]
        )
        big, cover = (
            cv2.warpAffine(
                cv2.GaussianBlur(a, (0, 0), 0.6),
                move,
                (bw, bh),
                flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
            )
            for a in (big, cover)
        )
        big += (big - cv2.GaussianBlur(big, (0, 0), 1.4)) * 0.3
        out.append((name, u8(big), u8(cover), bx, by))
    return out


def build(root, desk, photos, upscale):
    """`photo` is the empty desk; each photo-<mission> has the pieces and, only to look at, the
    whole picture. Replaces the background in `screens`."""
    screens.set_background(*upscale(widen_desk(desk)))
    screens.rng = np.random.default_rng(11)
    empty = screens.finish(screens.bg)
    out = Path(root, "photo")
    out.mkdir()
    head = players.layout((W, H), []).replace("\n\n[text]", "\nanywhere=1\n\n[text]")
    players.write_files(out, [empty], head)
    for gallery, pieces in photos.items():
        out = Path(root, f"photo-{gallery.lower()}")
        out.mkdir()
        cuts = cut(pieces, upscale)
        width = max(colour.shape[1] for _, colour, *_ in cuts)
        sheet = np.zeros((sum(colour.shape[0] for _, colour, *_ in cuts), 2 * width, 3), np.uint8)
        text, row, whole = "[pieces]\n", 0, empty.astype(np.float32)
        for name, colour, cover, x, y in cuts:
            h, w = cover.shape
            sheet[row : row + h, :w] = colour
            sheet[row : row + h, width : width + w] = cover[..., None]
            text += f"{name}={x},{y},{w},{h},{row}\n"
            row += h
            k = cover[..., None].astype(np.float32) / 255
            r = whole[y : y + h, x : x + w]
            r[:] = r * (1 - k) + colour * k
        text += f"sheet={width},{row}\n"
        screens.save(out / "pieces.bmp", sheet)
        screens.save(out / "normal.bmp", u8(whole))
        (out / "layout.ini").write_text(text, encoding="ascii")
