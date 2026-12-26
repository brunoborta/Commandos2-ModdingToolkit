"""Build HD versions of the game's videos for ModernPatch, to look at or to install.

Reads DATA/WOFIP and never changes the game's own files. Needs FFmpeg on PATH.
"""

import argparse
import json
import shutil
import struct
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from build import wait_for_the_game  # noqa: E402

# Name and frames of each one in the Steam version, always at 25 fps.
FILMS = {"DATALE00": 2225, "DATALE01": 2425}  # wartime footage: the model would invent faces
RENDERED = {
    **{"DATAEI": 400, "DATARO": 400, "DATALKA": 1600, "DATALKB": 400, "DATALKH": 500, "DATALKL": 500},
    **{"DATALKLL": 1300, "DATALKN": 650, "DATALKS": 325, "DATALKT": 400, "DATALKU": 625, "DATALKW": 275},
    **{"DATALKY": 500, "DATALKZ": 250},
}
PROCESSES = ("bicubic", "anime", "general", "real")  # the last three are models of preview_video.py
SAMPLE = 125  # frames, from the middle
SIZES = {(640, 480): (1440, 1080), (640, 240): (1920, 720)}
FF = ["ffmpeg", "-v", "error", "-y"]


def inspect(path):
    out = sp.check_output(["ffprobe", "-v", "error", "-count_packets", "-show_streams", "-of", "json", path])
    streams = {s["codec_type"]: s for s in json.loads(out)["streams"]}
    video = streams["video"]
    if video["r_frame_rate"] != "25/1" or streams["audio"]["codec_name"] != "wmav2":
        raise ValueError(f"Unexpected format in {path}")
    return (video["width"], video["height"]), int(video["nb_read_packets"])


def upscaled(source, size, first, count, model, live=None):
    """The frames as RGB bytes, four times larger if there is a model"""

    w, h = size
    # No -xerror: two of the originals have a frame with a few damaged blocks, which FFmpeg hides.
    cmd = [
        *FF,
        "-i",
        source,
        "-an",
        "-vf",
        f"trim=start_frame={first}",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "-",
    ]
    start = shown = time.perf_counter()
    with sp.Popen(cmd, stdout=sp.PIPE) as decoder:
        for i in range(count):
            raw = decoder.stdout.read(w * h * 3)
            if len(raw) != w * h * 3:
                raise ValueError(f"{source} ends too soon")
            original = raw
            if model:
                raw = enlarge(raw, w, h, model)
            yield raw
            now = time.perf_counter()
            if now - shown > 1:
                shown = now
                if live and model:
                    picture(original, raw, w, h, live)
                left = (now - start) / (i + 1) * (count - i - 1)
                print(f"{i + 1}/{count} frames, {left:.0f} s left", flush=True)
        decoder.kill()  # a sample ends before the video does


def picture(before, after, w, h, path):
    """The frame just made, for the viewer: a bitmap with the original in the left half"""
    import numpy as np

    out = np.frombuffer(after, np.uint8).reshape(h * 4, w * 4, 3)[::2, ::2].copy()
    out[:, :w] = np.frombuffer(before, np.uint8).reshape(h, w, 3).repeat(2, 0).repeat(2, 1)[:, :w]
    head = struct.pack(
        "<2sIIIIiiHHIIiiII", b"BM", 54 + out.size, 0, 54, 40, w * 2, -h * 2, 1, 24, 0, 0, 0, 0, 0, 0
    )
    partial = path.with_suffix(".part")
    partial.write_bytes(head + out[:, :, ::-1].tobytes())
    try:
        partial.replace(path)
    except PermissionError:
        pass  # the viewer is reading the last one


def enlarge(raw, w, h, model):
    import torch

    with torch.inference_mode():
        x = torch.frombuffer(bytearray(raw), dtype=torch.uint8).view(h, w, 3).cuda()
        y = model(x.permute(2, 0, 1)[None].half() / 255)[0].clamp(0, 1)
        return (y * 255).round().byte().permute(1, 2, 0).contiguous().cpu().numpy().tobytes()


def load(process):
    if process == "bicubic":
        return None
    from preview_video import load_model

    return load_model(process)


def render(source, target, model, sample=False, live=None):
    size, count = inspect(source)
    if size not in SIZES or count != {**RENDERED, **FILMS}[source.stem.upper()]:
        sys.exit(f"{source.name} differs from the Steam version; nothing was installed")
    width, height = SIZES[size]
    scale = 4 if model else 1
    first = (count - SAMPLE) // 2 if sample else 0
    count = SAMPLE if sample else count
    # The game plays it with the decoders of Windows: WMV 8, and the original sound untouched.
    cmd = [
        *FF,
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{size[0] * scale}x{size[1] * scale}",
        "-r",
        "25",
    ]
    cut = ["-ss", str(first / 25), "-t", str(count / 25)] if sample else []
    cmd += [
        "-i",
        "-",
        *cut,
        "-i",
        source,
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:a",
        "wmav2" if sample else "copy",
    ]
    cmd += [
        "-vf",
        f"scale={width}:{height}:flags=bicubic",
        "-c:v",
        "wmv2",
        "-pix_fmt",
        "yuv420p",
        "-q:v",
        "3",
    ]
    with sp.Popen([*cmd, "-g", "50", "-f", "asf", target], stdin=sp.PIPE) as encoder:
        with encoder.stdin:
            for frame in upscaled(source, size, first, count, model, live):
                encoder.stdin.write(frame)
    if encoder.returncode or inspect(target) != ((width, height), count):
        raise RuntimeError(f"Could not encode {target.name}")


def for_viewer(source, out, sample):
    """What the viewer plays: WebView2 has no WMV, so H.264 made from the finished file"""
    cmd = [*FF, "-i", source, "-map", "0:v"]
    frames = "setpts=N/25/TB"
    if sample:
        first = (inspect(source)[1] - SAMPLE) // 2
        frames = f"trim=start_frame={first}:end_frame={first + SAMPLE},{frames}"
    cmd += [
        "-vf",
        frames,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "12",
        "-g",
        "12",
        "-pix_fmt",
        "yuv420p",
    ]
    sp.run([*cmd, "-movflags", "+faststart", out], check=True)


def tidy(folder):
    """Remove what a stopped run left"""
    for left in folder.glob(".build-*"):
        shutil.rmtree(left)


def preview(game, cache, name, process, sample):
    """Render one video into the viewer's cache, next to the original"""
    out = cache / (f"{name}-sample" if sample else name)
    out.mkdir(parents=True, exist_ok=True)
    tidy(out)
    live = cache / "live.bmp"
    live.unlink(missing_ok=True)
    source = game / "DATA/WOFIP" / f"{name}.pop"
    with tempfile.TemporaryDirectory(dir=out, prefix=".build-") as tmp:
        tmp = Path(tmp)
        print("Loading…", flush=True)
        render(source, tmp / f"{process}.pop", load(process), sample, live)
        print("Preparing the comparison…", flush=True)
        for_viewer(tmp / f"{process}.pop", tmp / f"{process}.mp4", False)
        if not (out / "original.mp4").is_file():
            for_viewer(source, tmp / "original.mp4", sample)
        sp.run([*FF, "-i", tmp / f"{process}.pop", "-map", "0:a", tmp / "sound.wav"], check=True)
        for file in tmp.iterdir():
            file.replace(out / file.name)


def install(files, out, step):
    """Put {name: (file, process)} in the game and note how each one was made"""
    wait_for_the_game(step)
    for name, (file, _) in files.items():
        # A copy first, so the game never finds half a file.
        partial = out / f"{name}.part"
        shutil.copyfile(file, partial)
        partial.replace(out / f"{name}.pop")
    made = {**chosen(out), **{name: process for name, (_, process) in files.items()}}
    (out / "processes.json").write_text(json.dumps(made, indent=1), encoding="utf-8")


def chosen(out):
    try:
        return json.loads((out / "processes.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="folder with Comm2.exe and DATA/WOFIP")
    parser.add_argument("--out", type=Path, help="default: <game>/Commandos2-ModernPatch/hd/videos")
    parser.add_argument("--only", choices=[*RENDERED, *FILMS])
    parser.add_argument("--process", choices=PROCESSES, help="default: the one last installed for each video")
    parser.add_argument("--cache", type=Path, help="folder of the viewer's renders, for the next three")
    parser.add_argument("--mode", choices=["sample", "whole", "install"], help="needs the other options")
    args = parser.parse_args()
    if args.mode and not (args.cache and args.only and args.process):
        parser.error("--mode needs --cache, --only and --process")
    if args.mode in ("sample", "whole"):
        return preview(args.game, args.cache, args.only, args.process, args.mode == "sample")
    out = args.out or args.game / "Commandos2-ModernPatch" / "hd" / "videos"
    if not args.out and not out.parents[1].is_dir():
        sys.exit(f"ModernPatch is not installed in {args.game}")
    out.mkdir(parents=True, exist_ok=True)
    tidy(out)
    start = time.perf_counter()

    def step(text):
        print(f"[{time.perf_counter() - start:5.1f}s] {text}", flush=True)

    if args.mode == "install":
        file = args.cache / args.only / f"{args.process}.pop"
        if not file.is_file():
            sys.exit("Render the whole video first")
        install({args.only: (file, args.process)}, out, step)
        return step(f"Done: {out}")

    before, models = chosen(out), {}
    names = [name for name in (*RENDERED, *FILMS) if args.only in (None, name)]
    # Finish every video before replacing any, so a failure keeps the old ones.
    with tempfile.TemporaryDirectory(dir=out, prefix=".build-") as tmp:
        files = {}
        for i, name in enumerate(names):
            process = args.process or before.get(name) or ("bicubic" if name in FILMS else "anime")
            step(f"Video {i + 1}/{len(names)}: {name}, {process}")
            if process not in models:
                models[process] = load(process)
            files[name] = Path(tmp) / f"{name}.pop", process
            render(args.game / "DATA/WOFIP" / f"{name}.pop", files[name][0], models[process])
        install(files, out, step)
    step(f"Done: {out}")


if __name__ == "__main__":
    main()
