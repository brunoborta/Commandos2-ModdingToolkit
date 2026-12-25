"""Generate lossless local comparison references for the two complete intros."""
import argparse
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
MOVIES = {"pyro": ("DATARO.pop", "anime"), "history": ("DATALE00.pop", "bicubic")}


def references(source, dest, clip, player):
    with TemporaryDirectory(dir=dest) as work:
        original = Path(work) / f"{clip}-original.webm"
        ff = ["ffmpeg", "-v", "error", "-xerror", "-y"]
        sp.run(ff + ["-i", str(source), "-an", "-fps_mode", "passthrough", "-c:v", "libvpx-vp9",
                     "-lossless", "1", "-threads", "6", "-row-mt", "1", "-speed", "5",
                     "-g", "25", str(original)], check=True)
        for label, path in [("source", source), ("aac", player)]:
            # First decoded WMA samples start at 93 ms in both Steam intros.
            # AAC already contains the corresponding padding in the player MP4.
            delay = ["-af", "adelay=2051S:all=1"] if label == "source" else []
            sp.run(ff + ["-i", str(path), "-map", "0:a:0", *delay, "-c:a", "pcm_f32le",
                         str(Path(work) / f"{clip}-{label}.wav")], check=True)
        for out in Path(work).iterdir():
            out.replace(dest / out.name)
            print(dest / out.name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("--bin", type=Path, default=ROOT / "target/debug")
    args = parser.parse_args()
    dest = args.bin / "video-cache/full"
    for clip, (filename, method) in MOVIES.items():
        references(args.game / "DATA/WOFIP" / filename, dest, clip, dest / f"{clip}-{method}.mp4")
