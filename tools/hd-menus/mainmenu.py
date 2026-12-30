"""HD main menu: decode DATA/WOFIP/tst.arlc, widen it to 16:9 and pack its animation.

The game's file holds a 640x480 RGB565 picture and two swaying palms (51 frames
each). The game advances them at different speeds, so they stay separate here.
"""

import hashlib
import shutil
import struct
from pathlib import Path

import cv2
import numpy as np

import background
import screens

SOURCE = "DATA/WOFIP/tst.arlc"
SHA256 = "d3fc488373c470f115490b99b77a663e6f8165577136dc2920539658265ffe97"
W, H = 1920, 1080
# Per folder: the buttons with their original y, and where the first one is now and the next ones.
# The original 2001 version (GOG) also has Multiplayer.
MENUS = {
    "main": ((("SINGLE PLAYER", 193), ("OPTIONS", 250), ("CREDITS", 306), ("EXIT", 361)), 590, 92),
    "main-multiplayer": (
        (("SINGLE PLAYER", 194), ("MULTIPLAYER", 250), ("OPTIONS", 306), ("CREDITS", 362), ("EXIT", 418)),
        560,
        88,
    ),
}
HALF_WIDTH = {"SINGLE PLAYER": 300, "MULTIPLAYER": 260, "OPTIONS": 190, "CREDITS": 190, "EXIT": 120}
CX, CAP = 960, 38
# The picture is cropped to 16:9 after its borders are stretched a little: columns
# left of LEFT and right of RIGHT hold neither the emblem nor the title.
LEFT, LEFT_GAIN, RIGHT, RIGHT_GAIN, TOP = 46, 12, 548, 48, 8
SPLIT = 1000  # HD column between the two palms


def to_bgr(p):
    channels = (p & 31) * 255 // 31, ((p >> 5) & 63) * 255 // 63, (p >> 11) * 255 // 31
    return np.dstack(channels).astype(np.uint8)


def decode(data):
    """Return the still picture and, per frame, the picture with both palms moved"""
    magic, w, h, count = struct.unpack_from("<4s3I", data)
    if (magic, w, h, count) != (b"rlcA", 640, 480, 2):
        raise ValueError("Unexpected main menu animation")
    still = np.frombuffer(data, "<u2", w * h, 16).reshape(h, w)
    frames = [still.copy() for _ in range(51)]
    pos = 16 + 2 * w * h
    for _ in range(count):
        n, x0, y0 = struct.unpack_from("<I2f", data, pos + 36)
        x0, y0 = int(x0), int(y0)
        pos += 48
        if n != len(frames):
            raise ValueError("Unexpected number of frames")
        for frame in frames:
            magic, rw, rh, _, size = struct.unpack_from("<4s4I", data, pos)
            pos += 20
            rows = struct.unpack_from(f"<{rh}I", data, pos)
            for y, row in enumerate(rows):
                p, x = pos + 4 * rh + row, 0
                while x < rw:
                    skip, run = data[p], data[p + 1]
                    x += skip
                    frame[y0 + y, x0 + x : x0 + x + run] = np.frombuffer(data, "<u2", run, p + 2)
                    x += run
                    p += 2 + 2 * run
            pos += size
    if pos != len(data):
        raise ValueError("Unexpected data after the main menu animation")
    return to_bgr(still), [to_bgr(f) for f in frames]


def border(width, gain):
    """Source distance for an output distance: unit slope inside, widest at the edge"""
    t = np.linspace(0, 1, 4001)
    return lambda d: np.interp(d, t * width + gain * t**3, t * width)


def warp_maps():
    full = 640 + LEFT_GAIN + RIGHT_GAIN
    x = (np.arange(2 * W) + 0.5) / (2 * W) * full
    y = TOP + (np.arange(2 * H) + 0.5) / (2 * H) * full * H / W
    left, right = LEFT + LEFT_GAIN, RIGHT + LEFT_GAIN
    sx = x - LEFT_GAIN
    sx = np.where(x < left, LEFT - border(LEFT, LEFT_GAIN)(left - x), sx)
    sx = np.where(x > right, RIGHT + border(640 - RIGHT, RIGHT_GAIN)(x - right), sx)
    return np.meshgrid((sx * 4 - 0.5).astype(np.float32), (y * 4 - 0.5).astype(np.float32))


def place(picture, maps):
    big = cv2.remap(picture, *maps, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)


def shade(items, first, step):
    """Darken the middle a little, to keep the lettering readable"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cy = first + (len(items) - 1) / 2 * step
    return (1 - 0.42 * np.exp(-((((xx - CX) / 360) ** 2 + ((yy - cy) / 230) ** 2) ** 1.5)))[..., None]


def lettering(picture, hot, items, first, step):
    screens.rng = np.random.default_rng(11)
    screens.paper = picture
    img = picture.copy()
    for i, (text, _) in enumerate(items):
        y = first + i * step
        if hot:
            mask, _ = screens.lettering(text, CAP, 3)
            h, w = mask.shape
            glow = np.zeros((H, W), np.float32)
            glow[y - CAP : y - CAP + h, CX - w // 2 : CX - w // 2 + w] = mask
            glow = cv2.GaussianBlur(glow, (0, 0), 14)[..., None] * 0.75
            img = img * (1 - glow) + np.array((120, 190, 255), np.float32) * glow
        screens.write(img, text, CX, y, CAP, 3, (255, 252, 244) if hot else (206, 198, 184))
    return np.clip(img, 0, 255).astype(np.uint8)


def control(text, y):
    half = HALF_WIDTH[text]
    return CX - half, y - 38, CX + half, y + 38


def dither565(img):
    """Same ordered dither as ModernPatch uses for the bitmaps, so both match"""
    bayer = np.array(((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5)), np.uint16)
    d = np.tile(bayer, (H // 4, W // 4))
    b, g, r = (img[..., c].astype(np.uint16) for c in range(3))
    b, g, r = np.minimum(255, b + d // 2), np.minimum(255, g + d // 4), np.minimum(255, r + d // 2)
    return ((r >> 3) << 11 | (g >> 2) << 5 | b >> 3).astype("<u2")


def pack_palm(frames, masks, x0, x1):
    """x, y, w, h, frame count; then per frame its size and, per row, a run count and
    runs of (skip, length, RGB565 pixels). All 16 bits except the frame sizes."""
    union = np.any([m[:, x0:x1] for m in masks], 0)
    ys, xs = np.where(union.any(1))[0], np.where(union.any(0))[0]
    x0, x1, y0, y1 = x0 + xs[0], x0 + xs[-1] + 1, ys[0], ys[-1] + 1
    out = [struct.pack("<5H", x0, y0, x1 - x0, y1 - y0, len(frames))]
    for frame, mask in zip(frames, masks):
        rows = []
        for y in range(y0, y1):
            line = np.concatenate(([0], mask[y, x0:x1].astype(np.int8), [0]))
            edges = np.flatnonzero(np.diff(line)).reshape(-1, 2)
            rows.append(struct.pack("<H", len(edges)))
            last = 0
            for a, b in edges:
                rows.append(struct.pack("<2H", a - last, b - a) + frame[y, x0 + a : x0 + b].tobytes())
                last = b
        data = b"".join(rows)
        out.append(struct.pack("<I", len(data)) + data)
    return b"".join(out)


def movement(frame, still):
    """Coverage of the moving parts at 4x, slightly larger than the changed pixels"""
    moved = (np.abs(frame.astype(int) - still).max(2) > 6).astype(np.uint8)
    moved = cv2.GaussianBlur(cv2.dilate(moved, np.ones((5, 5))).astype(np.float32), (0, 0), 1.5)
    return cv2.resize(moved, (2560, 1920))


def build(game, root, models, device, step):
    data = (game / SOURCE).read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit(f"{SOURCE} differs from the Steam version; nothing was built")
    still, frames = decode(data)
    maps = warp_maps()
    moving = [movement(frame, still) for frame in frames]

    def upscale(model, picture):
        margin = cv2.copyMakeBorder(picture, 0, 0, 8, 8, cv2.BORDER_REFLECT)
        return background.predict(model, margin, device)[:, 32:-32].astype(np.float32)

    general = background.load_model(models["general"], device)
    swinir = background.load_model(models["swinir"], device)
    base = upscale(general, still) * 0.6 + upscale(swinir, still) * 0.4
    moved_frames = []
    for i, frame in enumerate(frames):
        if i % 10 == 0:
            step(f"Main menu animation {i + 1}/{len(frames)}")
        moved = moving[i][..., None]
        # None: the palms are where the still picture has them
        moved_frames.append(place(base * (1 - moved) + upscale(general, frame) * moved, maps) if moved.any() else None)
    still_hd = place(base, maps)
    coverage = [place(m, maps) > 0.01 for m in moving]
    for name, menu in MENUS.items():
        draw(Path(root, name), still_hd, moved_frames, coverage, *menu)


def draw(out, still, frames, coverage, items, first, step):
    """One folder of files: the picture with these buttons, and the palms behind them"""
    dark = shade(items, first, step)
    picture = still * dark
    out.mkdir()
    normal, hover = (lettering(picture, hot, items, first, step) for hot in (False, True))
    # The palms sway behind the lettering.
    behind = (normal == np.clip(picture, 0, 255).astype(np.uint8)).all(2)
    screens.save(out / "normal.bmp", normal)
    screens.save(out / "hover.bmp", hover)

    packed, masks, still565 = [], [], dither565(normal)
    for frame, moved in zip(frames, coverage):
        if frame is not None:
            img, mask = frame * dark, moved & behind
        else:
            img, mask = picture, np.zeros((H, W), bool)
        packed.append(dither565(np.clip(img, 0, 255).astype(np.uint8)))
        # Leave out what already looks the same, unless the gap costs less than a new run.
        changed = (packed[-1] != still565).astype(np.uint8)
        changed = cv2.morphologyEx(changed, cv2.MORPH_CLOSE, np.ones((1, 3), np.uint8)) > 0
        masks.append(mask & changed)
    palms = [pack_palm(packed, masks, 0, SPLIT), pack_palm(packed, masks, SPLIT, W)]
    (out / "anim.bin").write_bytes(b"C2HA" + struct.pack("<3H", W, H, len(palms)) + b"".join(palms))
    shutil.copyfile(screens.FONT, out / "font.ttf")
    shutil.copyfile(screens.FONT.with_name("OFL.txt"), out / "font-license.txt")
    text = f"[screen]\nsize={W},{H}\n\n[text]\nfont=Stardos Stencil\nsize=27\n"
    for i, (name, y) in enumerate(items):
        text += f"\n[control{i}]\nto={','.join(map(str, control(name, first + i * step)))}\nfrom=320,{y}\n"
    (out / "layout.ini").write_text(text, encoding="ascii")
