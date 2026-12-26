"""Build HD versions of the game's videos for ModernPatch and install them.

Reads DATA/WOFIP and never changes the game's own files. Needs FFmpeg on PATH.
"""

import argparse
import json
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
SIZES = {(640, 480): (1440, 1080), (640, 240): (1920, 720)}
FF = ["ffmpeg", "-v", "error", "-y"]


def inspect(path):
    out = sp.check_output(["ffprobe", "-v", "error", "-count_packets", "-show_streams", "-of", "json", path])
    streams = {s["codec_type"]: s for s in json.loads(out)["streams"]}
    video = streams["video"]
    if video["r_frame_rate"] != "25/1" or streams["audio"]["codec_name"] != "wmav2":
        raise ValueError(f"Unexpected format in {path}")
    return (video["width"], video["height"]), int(video["nb_read_packets"])


def upscaled(source, size, count, model):
    """The frames as RGB bytes, four times larger if there is a model"""
    import torch

    w, h = size
    # No -xerror: two of the originals have a frame with a few damaged blocks, which FFmpeg hides.
    cmd = [*FF, "-i", source, "-an", "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    with sp.Popen(cmd, stdout=sp.PIPE) as decoder, torch.inference_mode():
        for _ in range(count):
            raw = decoder.stdout.read(w * h * 3)
            if len(raw) != w * h * 3:
                raise ValueError(f"{source} ends too soon")
            if model:
                x = torch.frombuffer(bytearray(raw), dtype=torch.uint8).view(h, w, 3).cuda()
                y = model(x.permute(2, 0, 1)[None].half() / 255)[0].clamp(0, 1)
                raw = (y * 255).round().byte().permute(1, 2, 0).contiguous().cpu().numpy().tobytes()
            yield raw


def render(source, target, count, model):
    size, found = inspect(source)
    if size not in SIZES or found != count:
        sys.exit(f"{source.name} differs from the Steam version; nothing was installed")
    width, height = SIZES[size]
    scale = 4 if model else 1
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
    cmd += ["-i", "-", "-i", source, "-map", "0:v", "-map", "1:a", "-c:a", "copy"]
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
            for frame in upscaled(source, size, count, model):
                encoder.stdin.write(frame)
    if encoder.returncode or inspect(target) != ((width, height), count):
        raise RuntimeError(f"Could not encode {target.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="folder with Comm2.exe and DATA/WOFIP")
    parser.add_argument("--out", type=Path, help="default: <game>/Commandos2-ModernPatch/hd/videos")
    parser.add_argument("--only", choices=[*RENDERED, *FILMS])
    args = parser.parse_args()
    out = args.out or args.game / "Commandos2-ModernPatch" / "hd" / "videos"
    if not args.out and not out.parents[1].is_dir():
        sys.exit(f"ModernPatch is not installed in {args.game}")
    from preview_video import load_model

    start = time.perf_counter()

    def step(text):
        print(f"[{time.perf_counter() - start:5.1f}s] {text}", flush=True)

    model = load_model("anime")
    films = [name for name in (*RENDERED, *FILMS) if args.only in (None, name)]
    out.mkdir(parents=True, exist_ok=True)
    # Finish every video before replacing any, so a failure keeps the old ones.
    with tempfile.TemporaryDirectory(dir=out, prefix=".build-") as tmp:
        for i, name in enumerate(films):
            step(f"Video {i + 1}/{len(films)}: {name}")
            count = RENDERED.get(name) or FILMS[name]
            source = args.game / "DATA/WOFIP" / f"{name}.pop"
            render(source, Path(tmp) / f"{name}.pop", count, model if name in RENDERED else None)
        wait_for_the_game(step)
        for file in Path(tmp).iterdir():
            file.replace(out / file.name)
    step(f"Done: {out}")


if __name__ == "__main__":
    main()
