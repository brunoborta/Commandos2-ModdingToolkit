"""Enlarge the interface of the missions of Commandos 2 for ModernPatch: portraits, buttons, items,
backpack and notebook.

Writes hud.bin and text.bin (text.py) in Commandos2-ModernPatch/hd. The game's files are never changed.
"""

import argparse
import hashlib
import struct
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import text

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/hd-menus")]
from build import wait_for_the_game  # noqa: E402
from controls import read_pck  # noqa: E402

FOLDER = "DATA/INTERFAZ/"
SHARP = ("4x-UltraSharpV2.safetensors", "2b5db674aa8f3864a696dccd1d07d7cc0500fbf220f35044cd30eee9a7f971a7")
SMOOTH = ("RealESRGAN_x4plus.pth", "4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1")
MODEL_SCALE = 4
SCALE = 3  # of the file: the interface at 2160 lines
MARGIN = 12
HALF = 128
TILE, OVERLAP = 192, 16

# pointers, screens that are not shown over a mission, and the photos glued in the notebook
LEFT_OUT = ("CURSOR", "CURMUNDO", "SAVELOAD", "COLECCIONARIO", "TERMINALCONSOLA", "MANUAL_LIBRETA", "BATCH", "LIB0000")
LEFT_OUT_NAMES = ("Durmiendo", "atolondrao", "sorpresa", "ExpInterrog", "Admira", "ContornoLupa")  # drawn in the map
# enlarged by both models and mixed: the sharp one alone hardens the skin
FACES = ("COMANDO", "ARTIFICI", "FRANCOTI", "CONDUCT", "LANCHERO", "ESPIA", "RATERO", "NATACHA", "WILSON", "WHISKY", "RYAN", "CARASSELECC", "INSIGNIA")


class Frame:
    def __init__(self, gallery, name, bgra, x, y):
        self.gallery, self.name, self.bgra, self.x, self.y = gallery, name, bgra, x, y

    def key(self):
        return self.bgra.shape, self.bgra.tobytes()

    def drawn(self):
        """Not one of the notes left by the developers, on magenta"""
        colours = self.bgra[self.bgra[..., 3] > 0].astype(int)
        magenta = (colours[:, 0] > 100) & (colours[:, 1] < 20) & (colours[:, 2] > 200)
        return len(colours) > 0 and magenta.mean() < 0.1 and not self.name.startswith(LEFT_OUT_NAMES)


def galleries(path):
    """The names of the GRL files of the interface (the tree is explained in controls.read_pck)"""
    found, folders, prefix, pos = [], [], "", 0
    with open(path, "rb") as f:
        while True:
            f.seek(pos)
            entry = f.read(48)
            if entry[36] == 255:
                prefix = folders.pop()
                if not folders:
                    return sorted(found)
                pos += 48
                continue
            name = prefix + entry[:36].split(b"\0")[0].decode("latin1")
            if entry[36] == 1:
                folders.append(prefix)
                prefix = name + "/"
                pos = struct.unpack_from("<I", entry, 44)[0]
                continue
            name = name.upper()
            if name.startswith(FOLDER) and name.endswith(".GRL") and not name[len(FOLDER) :].startswith(LEFT_OUT):
                found.append(name)
            pos += 48


def frames(gallery, data):
    """The pictures of a GRL (crates/commandos-core/src/lib.rs). Runs of clear, half, solid and half
    pixels take turns; the half ones are mixed with what is behind."""
    magic, version, count, palettes = struct.unpack_from("<4s3I", data)
    if magic != b"GFRL" or version != 100:
        raise ValueError("Unexpected gallery")
    base = 24 + 64 * count + 44 * palettes
    out = []
    for i in range(count):
        name = data[24 + 64 * i :][:32].split(b"\0")[0].decode("latin1")
        at, _, palette, kind, w, h, x, y = struct.unpack_from("<6I2i", data, 24 + 64 * i + 32)
        if not w or not h:
            continue
        if kind != 2:
            raise ValueError(f"Unexpected compression {kind}")
        colours = base + struct.unpack_from("<I", data, 24 + 64 * count + 44 * palette + 32)[0]
        colours = np.frombuffer(data, np.uint8, 768, colours).reshape(256, 3)[:, ::-1]
        rows = base + at + 4 + 4 * h
        bgra = np.zeros((h, w, 4), np.uint8)
        for row in range(h):
            p = rows + struct.unpack_from("<I", data, base + at + 4 + 4 * row)[0]
            column = phase = 0
            while column < w:
                run = data[p]
                p += 1
                if phase:
                    bgra[row, column : column + run, :3] = colours[np.frombuffer(data, np.uint8, run, p)]
                    bgra[row, column : column + run, 3] = 255 if phase == 2 else HALF
                    p += run
                column += run
                phase = (phase + 1) % 4
        out.append(Frame(gallery, name, bgra, x, y))
    return out


def fringe(bgra):
    """The half pixels along the outline, darkened by the black that was behind. Not those of a shadow,
    which are together."""
    half = (bgra[..., 3] == HALF).astype(np.uint8)
    return (half > 0) & (cv2.morphologyEx(half, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) == 0)


def colours_of(bgra):
    """The colours, carried on past the edge, as a picture to enlarge"""
    unknown = np.pad((bgra[..., 3] == 0) | fringe(bgra), MARGIN, constant_values=True)
    if unknown.all():  # nothing but fringe
        unknown = np.pad(bgra[..., 3] == 0, MARGIN, constant_values=True)
    colours = np.pad(bgra[..., :3], ((MARGIN, MARGIN), (MARGIN, MARGIN), (0, 0)), "edge")
    return cv2.inpaint(colours, unknown.astype(np.uint8), 2, cv2.INPAINT_TELEA)


def shape_of(bgra):
    """The alpha at MODEL_SCALE: the outline without its steps; cuts at the border stay straight"""
    if (bgra[..., 3] == 255).all():
        return np.full([MODEL_SCALE * n for n in bgra.shape[:2]], 255, np.uint8)
    alpha = np.pad(bgra[..., 3], MARGIN, "edge").astype(np.float32)
    alpha = cv2.resize(alpha, None, fx=MODEL_SCALE, fy=MODEL_SCALE, interpolation=cv2.INTER_LINEAR)
    alpha = (cv2.GaussianBlur(alpha, (0, 0), 0.5 * MODEL_SCALE) - HALF) * 1.7 + HALF
    cut = slice(MARGIN * MODEL_SCALE, -MARGIN * MODEL_SCALE)
    return alpha.clip(0, 255).round().astype(np.uint8)[cut, cut]


def finish(colours, alpha):
    """Premultiplied BGRA at SCALE"""
    cut = slice(MARGIN * MODEL_SCALE, -MARGIN * MODEL_SCALE)
    alpha = alpha[..., None].astype(np.float32)
    out = np.dstack([colours[cut, cut] * (alpha / 255), alpha])
    h, w = [n // MODEL_SCALE * SCALE for n in alpha.shape[:2]]
    return cv2.resize(out, (w, h), interpolation=cv2.INTER_AREA).round().clip(0, 255).astype(np.uint8)


def network(folder, wanted, step, pixels=150_000):
    import torch
    from spandrel import ModelLoader

    path = folder / wanted[0]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != wanted[1]:
        sys.exit(f"Missing or unexpected model {path}; see README.md")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        step("No NVIDIA card found: with the processor this takes hours")
    if path.suffix == ".safetensors":
        from safetensors.torch import load_file

        model = ModelLoader().load_from_state_dict(load_file(path)).eval().to(device)
    else:
        model = ModelLoader().load_from_file(path).eval().to(device)

    def run(pictures):
        """Large pictures go in tiles that overlap: whole, they do not fit in the memory of the card"""
        parts, places = [], []
        for i, picture in enumerate(pictures):
            h, w = picture.shape[:2]
            for y in range(0, max(1, h - 2 * OVERLAP), TILE - 2 * OVERLAP):
                for x in range(0, max(1, w - 2 * OVERLAP), TILE - 2 * OVERLAP):
                    parts.append(picture[y : y + TILE, x : x + TILE])
                    places.append((i, y, x))
        out = [np.empty((p.shape[0] * MODEL_SCALE, p.shape[1] * MODEL_SCALE, 3), np.uint8) for p in pictures]
        for (i, y, x), large in zip(places, small(parts)):
            top, left = OVERLAP * (y > 0), OVERLAP * (x > 0)
            into = out[i][(y + top) * MODEL_SCALE :, (x + left) * MODEL_SCALE :]
            large = large[top * MODEL_SCALE :, left * MODEL_SCALE :]
            into[: large.shape[0], : large.shape[1]] = large
        return out

    def small(pictures):
        order = sorted(range(len(pictures)), key=lambda i: max(pictures[i].shape))
        out = [None] * len(pictures)
        start = 0
        while start < len(order):
            step(f"Enlarging the interface, {100 * start // len(order)}%")
            some = []
            for i in order[start : start + 16]:
                side = -(-max(pictures[i].shape) // 16) * 16
                if some and (len(some) + 1) * side * side > pixels:
                    break
                some.append(i)
            start += len(some)
            side = -(-max(max(pictures[i].shape) for i in some) // 16) * 16
            pad = [np.pad(p, ((0, side - p.shape[0]), (0, side - p.shape[1]), (0, 0)), "edge") for p in (pictures[i] for i in some)]
            x = torch.from_numpy(np.stack(pad)[..., ::-1].copy()).permute(0, 3, 1, 2).float().to(device) / 255
            with torch.inference_mode(), torch.autocast(device, torch.bfloat16, enabled=device == "cuda"):
                y = model(x).float()
            if not torch.isfinite(y).all():
                raise ValueError("Non-finite model output")
            y = (y.clamp(0, 1) * 255).round().byte().permute(0, 2, 3, 1).cpu().numpy()[..., ::-1]
            for i, big in zip(some, y):
                h, w = pictures[i].shape[:2]
                out[i] = big[: h * MODEL_SCALE, : w * MODEL_SCALE]
        return out

    return run


def is_face(frame):
    return Path(frame.gallery).stem in FACES


def enlarge(found, sharp, smooth):
    """An HD picture for each frame"""
    unique = {}
    for frame in found:
        unique.setdefault(frame.key(), frame)
    source = {key: colours_of(frame.bgra) for key, frame in unique.items()}
    large = dict(zip(source, sharp(list(source.values()))))
    faces = [key for key, frame in unique.items() if is_face(frame)]
    for key, other in zip(faces, smooth([source[key] for key in faces])):
        large[key] = ((large[key].astype(np.uint16) + other + 1) // 2).astype(np.uint8)
    done = {key: finish(large[key], shape_of(frame.bgra)) for key, frame in unique.items()}
    return [done[frame.key()] for frame in found]


def pack(found, pictures):
    """The file that ModernPatch reads (src/hud_hd.h): each picture as in the game, to know it by, and
    enlarged. Pixels are 0xAARRGGBB, premultiplied."""
    known, entries = set(), []
    for frame, picture in zip(found, pictures):
        key = (frame.key(), frame.x, frame.y)
        if key not in known:
            known.add(key)
            entries.append((frame, picture))
    head = struct.pack("<4s3I", b"C2HH", 1, len(entries), SCALE)
    at = len(head) + 24 * len(entries)
    body, placed = [], {}
    for frame, picture in entries:
        if id(picture) not in placed:
            placed[id(picture)] = at, at + frame.bgra.nbytes
            body += [frame.bgra.tobytes(), picture.tobytes()]
            at += frame.bgra.nbytes + picture.nbytes
        h, w = frame.bgra.shape[:2]
        head += struct.pack("<2I2i2I", w, h, frame.x, frame.y, *placed[id(picture)])
    return head + b"".join(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="folder with Comm2.exe and DATA.PCK")
    parser.add_argument("--out", type=Path, help="folder of hud.bin and text.bin; default: <game>/Commandos2-ModernPatch/hd")
    parser.add_argument("--models", type=Path, default=ROOT / "target/models")
    args = parser.parse_args()
    if not args.out and not (args.game / "Commandos2-ModernPatch").is_dir():
        sys.exit(f"ModernPatch is not installed in {args.game}")
    out = args.out or args.game / "Commandos2-ModernPatch/hd"
    start = time.perf_counter()

    def step(text):
        print(f"[{time.perf_counter() - start:5.1f}s] {text}", flush=True)

    step("Reading the interface from DATA.PCK")
    names = galleries(args.game / "DATA.PCK")
    found = [f for n, data in zip(names, read_pck(args.game / "DATA.PCK", names)) for f in frames(n, data) if f.drawn()]
    files = {"text.bin": text.build(args.game)}
    files["hud.bin"] = pack(found, enlarge(found, network(args.models, SHARP, step), network(args.models, SMOOTH, step)))
    out.mkdir(parents=True, exist_ok=True)
    if not args.out:
        wait_for_the_game(step)
    for name, data in files.items():
        tmp = (out / name).with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(out / name)
    step("Done")


if __name__ == "__main__":
    main()
