"""Build the HD menu pack for ModernPatch from an installed copy of Commandos 2.

Reads DATA.PCK and never changes the game's own files.
"""

import argparse
import hashlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import back
import background
import controls
import credits
import history
import ingame
import loadgame
import loading
import mainmenu
import medals
import missions
import photos
import players
import results
import screens

ROOT = Path(__file__).resolve().parents[2]


def read_frames(cli, pck, sources, shapes={}, folders={}, alpha=False, gog={}):
    frames = {}
    for (gallery, index), digest in sources.items():
        name = f"DATA/{folders.get(gallery, 'MENUS')}/{gallery}.GRL"
        for number, wanted in [gog.get((gallery, index), (index, digest)), (index, digest)]:
            raw = subprocess.run([cli, "rgba", pck, name, str(number)], check=True, stdout=subprocess.PIPE).stdout
            if hashlib.sha256(raw).hexdigest() == wanted:
                break
        else:
            sys.exit(f"{name} frame {index} is not the one of the Steam or GOG version; nothing was built")
        rgba = np.frombuffer(raw, np.uint8).reshape(*shapes.get((gallery, index), (480, 640)), 4)
        frames[gallery, index] = rgba[..., [2, 1, 0, 3]] if alpha else rgba[..., 2::-1]
    return frames


def model_path(folder, name):
    filename, digest = background.MODELS[name]
    path = folder / filename
    if not path.is_file():
        sys.exit(f"Missing model {path}; see README.md")
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        sys.exit(f"Unexpected contents in {path}")
    return path


def wait_for_the_game(step):
    """An open game keeps the fonts locked, which would leave the pack half replaced"""
    asked = False
    while b"Comm2.exe" in subprocess.check_output(["tasklist", "/FI", "IMAGENAME eq Comm2.exe", "/NH"]):
        if not asked:
            step("Close Commandos 2 to install")
        asked = True
        time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="folder with Comm2.exe and DATA.PCK")
    parser.add_argument("--out", type=Path, help="output folder (default: <game>/Commandos2-ModernPatch/hd)")
    parser.add_argument("--bin", type=Path, default=ROOT / "target/debug")
    parser.add_argument("--models", type=Path, default=ROOT / "target/models")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    args = parser.parse_args()
    out = args.out or args.game / "Commandos2-ModernPatch" / "hd"
    if not args.out and not out.parent.is_dir():
        sys.exit(f"ModernPatch is not installed in {args.game}")

    start = time.perf_counter()

    def step(text):
        print(f"[{time.perf_counter() - start:5.1f}s] {text}", flush=True)

    models = {name: model_path(args.models, name) for name in background.MODELS}
    step("Reading the menu art from DATA.PCK")
    frames = read_frames(args.bin / "commandos.exe", args.game / "DATA.PCK", background.SOURCES)
    portraits = read_frames(
        args.bin / "commandos.exe", args.game / "DATA.PCK", players.SOURCES, players.SHAPES
    )
    maps = read_frames(args.bin / "commandos.exe", args.game / "DATA.PCK", missions.SOURCES, missions.SHAPES)
    saves = read_frames(args.bin / "commandos.exe", args.game / "DATA.PCK", loadgame.SOURCES)
    board = read_frames(args.bin / "commandos.exe", args.game / "DATA.PCK", medals.SOURCES, medals.SHAPES)
    waits = read_frames(
        args.bin / "commandos.exe",
        args.game / "DATA.PCK",
        loading.SOURCES,
        loading.SHAPES,
        loading.FOLDERS,
        alpha=True,
    )
    ends = read_frames(
        args.bin / "commandos.exe",
        args.game / "DATA.PCK",
        results.SOURCES,
        results.SHAPES,
        results.FOLDERS,
        alpha=True,
        gog=results.GOG,
    )
    desk = read_frames(
        args.bin / "commandos.exe", args.game / "DATA.PCK", photos.SOURCES, folders=photos.FOLDERS
    )
    torn = photos.read(args.bin / "commandos.exe", args.game / "DATA.PCK")
    album = credits.read(args.game / "DATA.PCK")
    step("Cleaning and widening the background")
    wide = background.widen(background.clean(frames))
    import torch

    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    networks = [background.load_model(models[name], device) for name in ("general", "swinir")]

    def upscale(picture):
        return [background.predict(network, picture, device) for network in networks]

    step(f"Upscaling the background on {device}")
    screens.set_background(*upscale(wide))
    paper = screens.bg

    out.mkdir(parents=True, exist_ok=True)
    # Finish every screen before replacing any, so a failure keeps the old pack.
    with tempfile.TemporaryDirectory(dir=out, prefix=".build-") as tmp:
        for name in screens.SCREENS:
            step(f"Drawing {name}")
            screens.write_pack(tmp, name)
        step("Drawing the menu of the missions")
        ingame.build(tmp)
        step("Drawing main")
        mainmenu.build(args.game, tmp, models, device, step)
        controls.build(args.bin / "commandos.exe", args.game, tmp, models, device, step)
        step("Drawing players")
        for name, buttons in (("confirm", players.CONFIRM), ("notice", players.NOTICE)):
            players.build_box(tmp, name, buttons, portraits["CONFIRMACION", 6], upscale)
        players.build(tmp, portraits["PLAYERS", 0], wide, upscale)
        step("Drawing missions")
        missions.build(tmp, maps, wide, upscale)
        step("Drawing load and save")
        loadgame.build(tmp, saves, wide, upscale)
        step("Drawing medals")
        medals.build(tmp, board, wide, upscale)
        step("Drawing the end of a mission")
        results.build(tmp, ends, wide, upscale)
        step("Drawing the loading screens")
        scenes = loading.build(tmp, waits, upscale)
        step("Drawing the texts that open a mission")
        screens.bg = screens.paper = paper
        history.build(tmp, scenes)
        back.build(tmp)
        step("Drawing the photos")
        photos.build(tmp, desk["COLECCIONARIO", 0], torn, upscale)
        step("Drawing the credits")
        credits.build(tmp, album, upscale)
        wait_for_the_game(step)
        for folder in Path(tmp).iterdir():
            (out / folder.name).mkdir(exist_ok=True)
            for file in folder.iterdir():
                file.replace(out / folder.name / file.name)
    step(f"Done: {out}")


if __name__ == "__main__":
    main()
