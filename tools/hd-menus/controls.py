"""Configure Controls: actions grouped by commando, drawn in advance for ModernPatch.

The keys depend on the player, so the key caps are written as separate pieces and
ModernPatch puts them in place. Everything else is one picture per tab.
"""

import hashlib
import shutil
import struct
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import background
import screens

SHA256 = (
    "888b1c51476c6a0c970bdffca783a6ce10b7cf3dd7356019481ea39956c7d20a"  # every picture used here, in order
)
GALLERY = "DATA/MENUS/CONFTECLADO.GRL"
KEYMAP = "DATA/INTERFAZ/MAPEADOINPUT.MSB"
TEXTS = "DATA/STR/GLOBAL.STR"
W, H = screens.W, screens.H
PRESETS = ("CLASSIC", "WASD", "ESDF")

STUN = ("ATON", "ATONTAR", 0, "ATONTAR")
KNIFE = ("TCUC", "CUCHILLO", 0, "CUCHILLO")
SNIPER = ("ARIF", "RIFLE", 0, "RIFLE")
# Tab: frame of its button, then for each action the game's text, the icon (gallery,
# frame) and the names in the key mapping that go together.
TABS = [
    (
        13,
        [
            ("TSAL", "SALIR", 0, "SALIR"),
            ("TEXA", "EXAMINA", 0, "EXAMINAR"),
            ("TPIS", "PISTOLA", 0, "PISTOLA"),
            ("TRIF", "RIFLECORTO", 0, "RIFLECORTO"),
            ("TMET", "METRALLETA", 0, "METRALLETA"),
            ("BOTI", "BOTIQUIN", 0, "BOTIQUIN"),
            ("PRIS", "PRISMAT", 0, "PRISMATICOS"),
            ("TENA", "TENAZAS", 0, "TENAZAS"),
            ("NARC", "NARCOTICOS", 0, "NARCOTICOS"),
            ("ESEN", "ESCALAENROLLABLE", 0, "ESCALA"),
            ("TSEN", "SENUELO", 0, "SENUELO SENUELOON SENUELOOFF"),
            ("TABC", "LANZARTABACO", 0, "TABACO"),
            ("TBOT", "BOTELLA", 0, "BOTELLA"),
            ("LACO", "LATACOMIDA", 0, "LATA_COMIDA"),
            ("TSIL", "SILBATO", 0, "SILBATO"),
            ("TDSO", "USOLDADO", 0, "DISFRAZSOLDADO DISFRAZPATRULLERO"),
            ("TDCI", "UCIVIL", 0, "DISFRAZCIVIL"),
            ("TVIG", "APOSTAR", 0, "AP_DEPIE"),
            ("TSUM", "SUMERGIR", 0, "SUMERGIR EMERGER"),
            ("ASBU", "ASOMARBUCEANDO", 0, "ASOMAR_BUCEANDO DESASOMAR_BUCEANDO"),
            ("DESP", "DESPEGAR", 0, "DESPEGAR ATERRIZAR"),
            ("SWHI", "SWHISKY", 0, "SOLTAR_A_WHISKY"),
        ],
    ),
    (2, [STUN, KNIFE, ("ENTR", "ENTERRARSE", 0, "ENTERRARSE")]),
    (
        3,
        [
            STUN,
            ("TGRA", "GRANADA", 0, "GRANADA"),
            ("LANZ", "LANZALL", 0, "LANZALLAMAS"),
            ("BAZO", "BAZOKA", 0, "BAZOOKA"),
            ("SOPL", "SOPLETE", 0, "SOPLETE"),
            ("MINA", "MINA", 0, "MINA"),
            ("MINC", "MINACONTRACARRO", 0, "MINACONTRACARRO"),
            ("TBOA", "BOMBAA", 0, "BOMBA_ACT"),
            ("TBOM", "BOMBA", 0, "BOMBA"),
            ("DETE", "DETECTOR", 0, "DETECTOR"),
        ],
    ),
    (4, [STUN, SNIPER]),
    (
        5,
        [
            STUN,
            KNIFE,
            ("ARPO", "ARPON", 0, "ARPON"),
            ("GARF", "GARFIO", 0, "GARFIO"),
            ("TZOD", "ZODIAK", 0, "ZODIAK"),
            ("BUCE", "BUCEO", 0, "PONER_TRAJE_BUZO QUITAR_TRAJE_BUZO"),
            ("CDPZ", "COMIDAPECES", 0, "COMIDAPECES"),
        ],
    ),
    (
        6,
        [
            STUN,
            ("PALA", "PALA", 0, "PALA"),
            ("MTOV", "MOLOTOV", 0, "MOLOTOV"),
            ("TBGA", "BOMBAGAS", 0, "BOMBA_GAS"),
            ("BOHU", "BOMBAHUMO", 0, "BOMBAHUMO"),
            ("CBTP", "CABLETRAMPA", 0, "CABLETRAMPA"),
            ("CEPO", "CEPO", 0, "CEPO"),
        ],
    ),
    (
        7,
        [
            ("JERI", "JERING", 0, "JERINGUILLA"),
            ("TINS", "INSIGNIA", 0, "INSIGNIA"),
            ("ESIR", "ESPIAVEAPUNTO", 0, "ESPIAIRA"),
            ("ESMI", "ESPIAMIRAR", 0, "ESPIAMIRAR"),
            ("TDCA", "UCABO", 0, "DISFRAZCABO"),
            ("TDOF", "UOFICIAL", 0, "DISFRAZOFICIAL"),
        ],
    ),
    (
        8,
        [
            STUN,
            ("MUNE", "MUNECO", 0, "MUNECO"),
            ("GANZ", "GANZUA", 0, "GANZUA"),
            ("PEGB", "PEGARSEABICHO", 0, "PEGARSE_BICHO"),
            ("ESSA", "ESCALASABANAS", 0, "ESCALA_SABANAS"),
        ],
    ),
    (
        9,
        [
            SNIPER,
            ("ATON", "GOLPEARCONBOTELLA", 0, "GOLPEAR_CON_BOTELLA"),
            ("TPIN", "DISTN", 0, "PINTALABIOS"),
            ("VNAT", "VESTIDONATACHA", 1, "PONER_VESTIDONATACHA"),
            ("TDCI", "UCIVIL", 0, "QUITAR_VESTIDONATACHA"),
        ],
    ),
    (
        12,
        [
            ("TVIG", "VIGILAR", 0, "AP_DEPIE"),
            ("TAPA", "APARROD", 0, "AP_ARRODILLADO"),
            ("TAPT", "APTUMB", 1, "AP_TUMBADO"),
            ("TAPV", "APVEN", 0, "APVEN"),
            ("ATAC", "NOATACAR", 0, "NOATACAR ATACAR"),
        ],
    ),
]
TAB_X = (190, 400, 560, 720, 880, 1040, 1200, 1360, 1520, 1730)
TAB_Y = 226
PANEL = (110, 326, 1810, 914)
AREA = (40, 106, 1880, 920)  # what changes with the tab
MESSAGE = (260, 926, 1660, 966)
FOOT = 1016
BOXES = (330, 750, 1170)
RESET = (1440, 978, 1740, 1054)
CELL, CAP = 72, 48  # sprite, key cap inside it

CREAM, DIM, HOT, INK = (222, 212, 176), (168, 158, 132), (255, 248, 226), (28, 24, 18)


def read_pck(path, names):
    """Raw files of DATA.PCK: a tree of 48-byte entries (name, kind, size, offset)"""
    found, folders, prefix, pos = {}, [], "", 0
    with open(path, "rb") as f:
        while True:
            f.seek(pos)
            entry = f.read(48)
            if entry[36] == 255:
                prefix = folders.pop()
                if not folders:
                    break
                pos += 48
                continue
            name = entry[:36].split(b"\0")[0].decode("latin1")
            size, offset = struct.unpack("<2I", entry[40:48])
            if entry[36] == 1:
                folders.append(prefix)
                prefix += name + "/"
                pos = offset
            else:
                if (prefix + name).upper() in names:
                    f.seek(offset)
                    found[(prefix + name).upper()] = f.read(size)
                pos += 48
    return [found[n] for n in names]


def read_pictures(cli, pck):
    wanted = [(GALLERY, 0)] + [(GALLERY, frame) for frame, _ in TABS]
    wanted += [(f"DATA/INTERFAZ/{a[1]}.GRL", a[2]) for _, actions in TABS for a in actions]
    listing = subprocess.run([cli, "inspect", pck], check=True, stdout=subprocess.PIPE).stdout.decode(
        "latin1"
    )
    sizes = {}
    for line in listing.splitlines():
        parts = line.split("\t")
        if len(parts) == 4 and "x" in parts[3]:
            sizes[parts[0].upper(), int(parts[1])] = (parts[0], *map(int, parts[3].split("x")))
    pictures, digest = {}, hashlib.sha256()
    wanted = list(dict.fromkeys(wanted))

    def read(key):
        command = [cli, "rgba", pck, sizes[key][0], str(key[1])]
        return subprocess.run(command, check=True, stdout=subprocess.PIPE).stdout

    with ThreadPoolExecutor(4) as pool:
        contents = list(pool.map(read, wanted))
    for key, raw in zip(wanted, contents):
        _, w, h = sizes[key]
        digest.update(raw)
        pictures[key] = np.frombuffer(raw, np.uint8).reshape(h, w, 4)[..., [2, 1, 0, 3]]
    if digest.hexdigest() != SHA256:
        raise SystemExit(f"The icons differ from the Steam version ({digest.hexdigest()}); nothing was built")
    return pictures


def upscale(model, picture, device):
    alpha = picture[..., 3:].astype(np.float32) / 255
    flat = (picture[..., :3] * alpha + np.array([24, 28, 30]) * (1 - alpha)).astype(np.uint8)
    flat = cv2.copyMakeBorder(flat, 8, 8, 8, 8, cv2.BORDER_REPLICATE)
    big = background.predict(model, flat, device)[32:-32, 32:-32]
    cover = np.full(big.shape[:2], 255, np.uint8)
    if picture[..., 3].min() < 255:
        soft = cv2.GaussianBlur(picture[..., 3], (0, 0), 0.6)
        cover = cv2.resize(soft, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    return np.dstack([big, cover])


def nine_slice(src, w, h, c):
    out = np.zeros((h, w, 3), np.float32)
    sh, sw = src.shape[:2]
    for y0, y1, v0, v1 in ((0, c, 0, c), (c, sh - c, c, h - c), (sh - c, sh, h - c, h)):
        for x0, x1, u0, u1 in ((0, c, 0, c), (c, sw - c, c, w - c), (sw - c, sw, w - c, w)):
            out[v0:v1, u0:u1] = cv2.resize(
                src[y0:y1, x0:x1], (u1 - u0, v1 - v0), interpolation=cv2.INTER_AREA
            )
    return out


def frame_art(still):
    """The original's left panel: its frame (without the scroll bar) and its inside"""
    c = still[..., :3].astype(np.float32)
    frame = c[70 * 4 : 416 * 4, 9 * 4 : 309 * 4].copy()
    w = frame.shape[1]
    frame[:, w // 2 :] = frame[:, : w - w // 2][:, ::-1]
    return cv2.resize(frame, None, fx=0.55, fy=0.55, interpolation=cv2.INTER_AREA), c[352:1592, 112:1048]


def panel(img, art, x0, y0, x1, y1, small=False):
    frame, inside = art
    w, h = x1 - x0, y1 - y0
    screens.soft_shadow(img, x0, y0, x1, y1, 16, 0.6)
    k = 0.55 if small else 1
    p = nine_slice(cv2.resize(frame, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), w, h, int(62 * k))
    if not small:
        ih, iw = inside.shape[:2]
        ch = min(ih, int(iw * (h - 60) / (w - 60)))
        y = (ih - ch) // 3
        plain = cv2.resize(inside[y : y + ch], (w - 60, h - 60), interpolation=cv2.INTER_CUBIC)
        a = np.zeros((h, w), np.float32)
        a[44:-44, 44:-44] = 1
        a = cv2.GaussianBlur(a, (0, 0), 7)[..., None]
        q = p.copy()
        q[30:-30, 30:-30] = plain
        p = p * (1 - a) + q * a
    mask = cv2.GaussianBlur(screens.rrect((h, w), 8, 8, w - 9, h - 9, 14), (0, 0), 1)[..., None]
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - mask) + p * mask


def icon(img, art, cx, cy, mw, mh, gain=1.0, glow=False):
    a = art.astype(np.float32)
    ys, xs = np.where(a[..., 3] > 40)
    cut = ys.max() >= a.shape[0] - 3 and a[..., 3].min() < 40
    a = a[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    if cut:  # drawn up to the edge of its button: let it fade instead
        n = a.shape[0] // 6
        a[-n:, :, 3] *= np.linspace(1, 0, n)[:, None]
    r = min(mw / a.shape[1], mh / a.shape[0], 1)
    w, h = int(a.shape[1] * r), int(a.shape[0] * r)
    a = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)
    x, y, p = int(cx - w / 2), int(cy - h / 2), 14
    cover = a[..., 3:] / 255
    spread = np.pad(cover[..., 0], p)
    v = img[y - p + 3 : y + h + p + 3, x - p + 3 : x + w + p + 3]
    v *= 1 - 0.65 * cv2.GaussianBlur(spread, (0, 0), 5)[..., None]
    if glow:
        v = img[y - p : y + h + p, x - p : x + w + p]
        g = np.clip(cv2.GaussianBlur(spread, (0, 0), 7) * 0.9, 0, 1)[..., None]
        v[:] = v * (1 - g) + np.array([110, 185, 245]) * g
    v = img[y : y + h, x : x + w]
    v[:] = v * (1 - cover) + np.clip(a[..., :3] * gain, 0, 255) * cover


def key_cap(img, letter, alt, cx, cy, hot):
    """A key in the brass of the original's slider"""
    s, x0, y0 = CAP, cx - CAP // 2, cy - CAP // 2
    shade = np.linspace(1, 0, s)[:, None, None]
    brass = np.array((150, 205, 232) if hot else (96, 140, 166), np.float32)
    grain = cv2.GaussianBlur(screens.rng.standard_normal((s, s)).astype(np.float32), (0, 0), 1.2)[..., None]
    t = np.broadcast_to(brass * (0.62 + 0.42 * shade) + grain * 9, (s, s, 3)).copy()
    t[:2] *= 1.35
    t[:, :2] *= 1.2
    t[-3:] *= 0.55
    t[:, -3:] *= 0.7
    m = screens.rrect((s, s), 0, 0, s - 1, s - 1, 6)[..., None]
    img[y0 : y0 + s, x0 : x0 + s] = img[y0 : y0 + s, x0 : x0 + s] * (1 - m) + np.clip(t, 0, 255) * m
    if alt:
        screens.write(img, "ALT", cx, cy - s * 0.2, int(s * 0.22), 0, INK, dark=True)
        screens.write(img, letter, cx, cy + s * 0.18, int(s * 0.34), 0, INK, dark=True)
    else:
        screens.write(img, letter, cx, cy, int(s * 0.42), 0, INK, dark=True)


def sprite(draw):
    """Colour and coverage of something drawn on the background, from its look on black and on white"""
    out = []
    for level in (0, 255):
        screens.rng = np.random.default_rng(5)
        img = np.full((H, W, 3), level, np.float32)
        draw(img, 200, 200)
        out.append(np.clip(img[200 - CELL // 2 : 200 + CELL // 2, 200 - CELL // 2 : 200 + CELL // 2], 0, 255))
    alpha = np.clip(1 - (out[1] - out[0]).mean(2) / 255, 0, 1)
    colour = np.clip(out[0] / np.maximum(alpha, 1e-3)[..., None], 0, 255)
    return colour, np.repeat(alpha[..., None] * 255, 3, 2)


def cap_sprites():
    """Rows: plain, ALT, and both highlighted. Columns: A to Z, ?, check mark"""

    def cap(letter, alt, hot):
        def draw(img, cx, cy):
            half = CAP // 2
            screens.soft_shadow(img, cx - half, cy - half, cx + half, cy + half, 4, 0.7)
            key_cap(img, letter, alt, cx, cy, hot)

        return draw

    def check(img, cx, cy):
        m = np.zeros((H, W), np.uint8)
        tick = np.array([[[cx - 9, cy], [cx - 2, cy + 8], [cx + 11, cy - 11]]])
        cv2.polylines(m, tick, False, 255, 5, cv2.LINE_AA)
        m = m[..., None] / 255.0
        img[:] = img * (1 - m) + np.array([200, 240, 255]) * m

    rows = []
    for hot in (False, True):
        for alt in (False, True):
            cells = [sprite(cap(c, alt, hot)) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ?"] + [sprite(check)]
            rows.append(np.hstack([c for c, _ in cells] + [a for _, a in cells]))
    return np.vstack(rows).round().astype(np.uint8)


def left(img, text, x, cy, cap, rgb):
    state = screens.rng.bit_generator.state
    w = screens.lettering(text, cap, 1)[0].shape[1]
    screens.rng.bit_generator.state = state
    screens.write(img, text, x + w / 2, cy, cap, 1, rgb)
    return w


def width(text, cap):
    state = screens.rng.bit_generator.state
    w = screens.lettering(text, cap, 1)[0].shape[1]
    screens.rng.bit_generator.state = state
    return w


def tab_button(img, art, i, on, hot=False):
    plate = i in (0, len(TABS) - 1)
    if on:
        g = np.zeros((H, W), np.float32)
        cv2.ellipse(g, (TAB_X[i], TAB_Y), (80, 66), 0, 0, 360, 1, -1)
        g = cv2.GaussianBlur(g, (0, 0), 18)[..., None] * 0.42
        img[:] = img * (1 - g) + np.array([120, 190, 235]) * g
    size = (236, 104) if plate else (170, 166 if on else 140)
    icon(img, art, TAB_X[i], TAB_Y, *size, gain=1.12 if on else 0.95 if hot else 0.62)


def grid(count):
    """Columns, first x, column width, first y, row height, icon width, text size"""
    if count <= 8:
        return 2, 190, 800, 432, 124, 130, 24
    if count <= 12:
        return 3, 166, 550, 432, 124, 104, 19
    return 4, 150, 412, 402, 88, 76, 15


def cells(count):
    cols, x0, dx, y0, dy, *_ = grid(count)
    return [(x0 + dx * (i % cols), y0 + dy * (i // cols)) for i in range(count)]


def foot(img, art, hot):
    panel(img, art, *RESET, small=True)
    screens.write(img, "RESET", (RESET[0] + RESET[2]) / 2, FOOT, 24, 2, HOT if hot else CREAM)
    rects = []
    for text, cx in zip(PRESETS, BOXES):
        w = width(text, 22)
        x = cx - (w + 52) // 2
        screens.soft_shadow(img, x, FOOT - 17, x + 34, FOOT + 17, 5, 0.7)
        img[FOOT - 17 : FOOT + 17, x : x + 34] *= 0.25
        cv2.rectangle(
            img, (x + 1, FOOT - 16), (x + 32, FOOT + 15), (110, 160, 190) if hot else (70, 95, 108), 3
        )
        left(img, text, x + 44, FOOT, 22, HOT if hot else DIM)
        rects.append(((x - 8, FOOT - 26, x + 52 + w, FOOT + 26), (x + 17, FOOT)))
    return rects


def build(cli, game, root, models, device, step):
    pck = game / "DATA.PCK"
    keymap, texts = read_pck(pck, (KEYMAP, TEXTS))
    names = {}
    for line in texts.decode("cp1252").splitlines():
        key, _, text = line.partition(" ")
        names[key] = text.split("#")[0].strip()
    model = background.load_model(models["general"], device)
    art = {k: upscale(model, p, device) for k, p in read_pictures(cli, pck).items()}
    frame = frame_art(art[GALLERY, 0])
    buttons = [art[GALLERY, f] for f, _ in TABS]
    out = Path(root, "controls")
    out.mkdir()

    screens.rng = np.random.default_rng(11)
    screens.paper = screens.bg.copy()  # the main menu leaves its own picture here
    grey = screens.bg.mean(2, keepdims=True) * np.array([0.86, 0.97, 1.0])
    plain = ((screens.bg * 0.45 + grey * 0.55) * 0.62).astype(np.float32)
    screens.write(plain, "KEYBOARD CONFIGURATION", W // 2, 76, 44, 4, (232, 224, 208))
    panel(plain, frame, *PANEL)
    pictures = []
    for hot in (False, True):
        img = plain.copy()
        screens.rng = np.random.default_rng(12)
        for i, button in enumerate(buttons):
            tab_button(img, button, i, False, hot)
        boxes = foot(img, frame, hot)
        pictures.append(img)
    screens.save(out / "normal.bmp", screens.finish(pictures[0]))
    screens.save(out / "hover.bmp", screens.finish(pictures[1]))
    screens.save(out / "caps.bmp", cap_sprites())

    j = lambda *a: ",".join(str(int(v)) for v in a)
    text = f"[screen]\nsize={W},{H}\n\n[text]\nfont=Stardos Stencil\nsize=27\n"
    text += f"\n[keys]\narea={j(*AREA)}\nmessage={j(*MESSAGE)}\ncell={CELL}\n"
    for i, (_, box) in enumerate(boxes):
        text += f"box{i}={j(*box)}\n"
    # Controls: the tabs, the three presets and Reset, in this order.
    places = [(x - 78, TAB_Y - 86, x + 78, TAB_Y + 86) for x in TAB_X] + [r for r, _ in boxes] + [RESET]
    for i, r in enumerate(places):
        text += f"\n[control{i}]\nto={j(*r)}\nfrom=2,2\n"
    for t, (_, actions) in enumerate(TABS):
        step(f"Drawing controls, tab {t + 1}/{len(TABS)}")
        img = plain.copy()
        screens.rng = np.random.default_rng(12)
        for i, button in enumerate(buttons):
            tab_button(img, button, i, i == t)
        _, _, dx, _, dy, iw, cap = grid(len(actions))
        for n, ((key, gallery, f, ids), (x, y)) in enumerate(zip(actions, cells(len(actions)))):
            icon(img, art[f"DATA/INTERFAZ/{gallery}.GRL", f], x + CAP + 18 + iw // 2, y, iw, int(dy * 0.74))
            name, tx = names[key].upper(), x + CAP + iw + 30
            words, room = name.split(), dx - CAP - iw - 46
            half = (len(words) + 1) // 2
            lines = (
                [name]
                if width(name, cap) <= room or len(words) == 1
                else [" ".join(words[:half]), " ".join(words[half:])]
            )
            for q, line in enumerate(lines):
                left(img, line, tx, y + (q - (len(lines) - 1) / 2) * cap * 1.75, cap, CREAM)
            to = (x - 12, y - dy // 2, x + dx - 12, y + dy // 2)
            text += f"\n[tab{t}.{n}]\nto={j(*to)}\ncap={j(x + CAP // 2, y)}\nname={name}\n"
            text += "actions=" + " ".join("BOTON_" + a for a in ids.split()) + "\n"
        x0, y0, x1, y1 = AREA
        screens.save(out / f"tab{t}.bmp", screens.finish(img)[y0:y1, x0:x1])
    (out / "default.msb").write_bytes(keymap)
    shutil.copyfile(screens.FONT, out / "font.ttf")
    shutil.copyfile(screens.FONT.with_name("OFL.txt"), out / "font-license.txt")
    (out / "layout.ini").write_text(text, encoding="cp1252")
