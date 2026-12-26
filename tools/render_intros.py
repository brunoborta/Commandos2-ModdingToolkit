"""Render the complete classic Steam intros without touching DATA/WOFIP."""
import argparse
import json
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory

from movie_references import references
from preview_video import CLIPS, FF, ROOT, encode

PRESETS = {"pyro": ("anime", 400), "history": ("bicubic", 2225)}


def verify(path, count, size, audio):
    result = sp.check_output([
        "ffprobe", "-v", "error", "-count_packets", "-show_streams", "-of", "json", str(path)
    ])
    streams = json.loads(result)["streams"]
    video, = [s for s in streams if s["codec_type"] == "video"]
    sound, = [s for s in streams if s["codec_type"] == "audio"]
    if (video["width"], video["height"]) != size or video["r_frame_rate"] != "25/1" or \
            int(video["nb_read_packets"]) != count or sound["codec_name"] != audio:
        raise ValueError(f"Unexpected Steam movie format or incomplete output: {path}")


def decoded(source, count):
    import torch
    cmd = FF + ["-xerror", "-i", str(source), "-an", "-fps_mode", "passthrough",
                "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    with sp.Popen(cmd, stdout=sp.PIPE) as decoder:
        with decoder.stdout:
            for i in range(count):
                raw = decoder.stdout.read(640 * 480 * 3)
                yield torch.frombuffer(bytearray(raw), dtype=torch.uint8).view(480, 640, 3)
                if (i+1) % 25 == 0:
                    print(f"{i+1}/{count}", flush=True)
            if decoder.stdout.read(1):
                raise ValueError("Extra source frames")
        if decoder.wait():
            raise RuntimeError("Movie decoding failed")


def render(game, dest, clip):
    source = game / "DATA/WOFIP" / CLIPS[clip][0]
    method, count = PRESETS[clip]
    verify(source, count, (640, 480), "wmav2")
    dest.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest) as work:
        video = Path(work) / "silent.mp4"
        encode(decoded(source, count), video, method)
        mux = FF + ["-i", str(video), "-i", str(source), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy"]
        master = Path(work) / f"{clip}-{method}.mkv"
        player = master.with_suffix(".mp4")
        sp.run(mux + ["-c:a", "copy", str(master)], check=True)
        sp.run(mux + ["-af", "aresample=async=1:first_pts=0", "-c:a", "aac", "-b:a", "128k",
                      "-movflags", "+faststart", str(player)], check=True)
        print("Preparing original and audio comparison…", flush=True)
        references(source, Path(work), clip, player)
        for out, codec in [(master, "wmav2"), (player, "aac")]:
            verify(out, count, (2560, 1920), codec)
        for out in (master, player, Path(work) / f"{clip}-original.webm",
                    Path(work) / f"{clip}-source.wav", Path(work) / f"{clip}-aac.wav"):
            out.replace(dest / out.name)
        print("Movies ready", flush=True)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("--bin", type=Path, default=ROOT / "target/debug")
    parser.add_argument("--only", choices=PRESETS)
    args = parser.parse_args()
    for name in PRESETS:
        if not args.only or name == args.only:
            render(args.game, args.bin / "video-cache/full", name)
