"""Enlarge the mouse pointers of Commandos 2 for ModernPatch.

Writes Commandos2-ModernPatch/hd/pointer.bin. The game's files are never changed.
"""

import argparse
import hashlib
import struct
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/hd-menus")]
from build import wait_for_the_game  # noqa: E402
from controls import read_pck  # noqa: E402

GALLERY = "DATA/INTERFAZ/CURSORES.GRL"
MODEL = ("4x-UltraSharpV2.safetensors", "2b5db674aa8f3864a696dccd1d07d7cc0500fbf220f35044cd30eee9a7f971a7")
SCALE = 4
MARGIN = 12
LENS = "ContornoLupa"  # goes around a view that the game draws at its own size


class Frame:
    def __init__(self, name, bgra, x, y):
        self.name, self.bgra, self.x, self.y = name, bgra, x, y

    def drawn(self):
        """Not one of the notes left by the developers, on magenta, nor the lens"""
        colours = self.bgra[self.bgra[..., 3] > 0].astype(int)
        magenta = (colours[:, 0] > 240) & (colours[:, 1] < 20) & (colours[:, 2] > 200)
        return len(colours) > 0 and magenta.mean() < 0.1 and not self.name.startswith(LENS)


def frames(data):
    """The pictures of a GRL (crates/commandos-core/src/lib.rs)"""
    magic, version, count, palettes = struct.unpack_from("<4s3I", data)
    if magic != b"GFRL" or version != 100:
        raise ValueError("Unexpected gallery")
    base = 24 + 64 * count + 44 * palettes
    out = []
    for i in range(count):
        name = data[24 + 64 * i :][:32].split(b"\0")[0].decode("latin1")
        at, _, palette, kind, w, h, x, y = struct.unpack_from("<6I2i", data, 24 + 64 * i + 32)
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
                    bgra[row, column : column + run, 3] = 255
                    p += run
                column += run
                phase = (phase + 1) % 4
        out.append(Frame(name, bgra, x, y))
    return out


def layers(bgra):
    """The colours, carried on past the edge, and the shape, as two pictures to enlarge"""
    border = (MARGIN, MARGIN, MARGIN, MARGIN, cv2.BORDER_CONSTANT)
    shape = cv2.copyMakeBorder(bgra[..., 3], *border)
    colours = cv2.copyMakeBorder(bgra[..., :3], *border)
    return cv2.inpaint(colours, (shape == 0).astype(np.uint8), 2, cv2.INPAINT_TELEA), np.dstack([shape] * 3)


def join(colours, shape):
    """Premultiplied BGRA"""
    alpha = ((shape.astype(np.float32).mean(2) - 127.5) * 1.6 + 127.5).clip(0, 255)[..., None]
    out = np.dstack([colours * (alpha / 255), alpha]).round().astype(np.uint8)
    cut = slice(MARGIN * SCALE, -MARGIN * SCALE)
    return out[cut, cut]


def network(path, step, batch=8):
    import torch
    from safetensors.torch import load_file
    from spandrel import ModelLoader

    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != MODEL[1]:
        sys.exit(f"Missing or unexpected model {path}; see README.md")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        step("No NVIDIA card found: with the processor this takes hours")
    model = ModelLoader().load_from_state_dict(load_file(path)).eval().to(device)

    def run(pictures):
        order = sorted(range(len(pictures)), key=lambda i: max(pictures[i].shape))
        out = [None] * len(pictures)
        for start in range(0, len(order), batch):
            step(f"Enlarging the pointers, {100 * start // len(order)}%")
            some = order[start : start + batch]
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
                out[i] = big[: h * SCALE, : w * SCALE]
        return out

    return run


def enlarge(found, run):
    """One picture for each frame, or None to leave the game's; many frames are the same picture"""
    wanted = {}
    for frame in found:
        if frame.drawn():
            wanted.setdefault((frame.bgra.shape, frame.bgra.tobytes()), frame.bgra)
    parts = [part for bgra in wanted.values() for part in layers(bgra)]
    large = run(parts)
    done = {key: join(large[2 * i], large[2 * i + 1]) for i, key in enumerate(wanted)}
    return [done.get((frame.bgra.shape, frame.bgra.tobytes())) for frame in found]


def pack(found, pictures):
    """The file that ModernPatch reads (src/pointer_hd.h). Pixels are premultiplied 0xAARRGGBB."""
    head = struct.pack("<4s3I", b"C2HP", 1, len(found), SCALE)
    at = len(head) + 20 * len(found)
    body, placed = [], {}
    for frame, picture in zip(found, pictures):
        offset = 0
        if picture is not None:
            offset = placed.get(id(picture))
            if offset is None:
                offset = placed[id(picture)] = at
                body.append(picture.tobytes())
                at += len(body[-1])
        h, w = frame.bgra.shape[:2]
        head += struct.pack("<2I2iI", w, h, frame.x, frame.y, offset)
    return head + b"".join(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="folder with Comm2.exe and DATA.PCK")
    parser.add_argument("--out", type=Path, help="default: <game>/Commandos2-ModernPatch/hd/pointer.bin")
    parser.add_argument("--models", type=Path, default=ROOT / "target/models")
    args = parser.parse_args()
    if not args.out and not (args.game / "Commandos2-ModernPatch").is_dir():
        sys.exit(f"ModernPatch is not installed in {args.game}")
    out = args.out or args.game / "Commandos2-ModernPatch/hd/pointer.bin"
    start = time.perf_counter()

    def step(text):
        print(f"[{time.perf_counter() - start:5.1f}s] {text}", flush=True)

    step("Reading the pointers from DATA.PCK")
    found = frames(read_pck(args.game / "DATA.PCK", [GALLERY])[0])
    data = pack(found, enlarge(found, network(args.models / MODEL[0], step)))
    out.parent.mkdir(parents=True, exist_ok=True)
    if not args.out:
        wait_for_the_game(step)
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(out)
    step("Done")


if __name__ == "__main__":
    main()
