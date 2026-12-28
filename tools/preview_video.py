"""Create silent, matching 3-second local comparison clips from the Steam movies."""
import argparse
import hashlib
from pathlib import Path
import subprocess as sp
import torch
from spandrel import ModelLoader
from preview_ai import MODELS

ROOT = Path(__file__).resolve().parents[1]
CLIPS = {"pyro": ("DATARO.pop", 4, "anime"), "history": ("DATALE00.pop", 4, "general")}
WEIGHTS = {
    "real": MODELS["real"],
    "anime": ("realesr-animevideov3.pth", "b8a8376811077954d82ca3fcf476f1ac3da3e8a68a4f4d71363008000a18b75d"),
    "general": ("realesr-general-x4v3.pth", "8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292"),
    "ultra2": ("4x-UltraSharpV2.safetensors", "2b5db674aa8f3864a696dccd1d07d7cc0500fbf220f35044cd30eee9a7f971a7"),
}
FF = ["ffmpeg", "-v", "error", "-y"]


def load_model(name):
    filename, digest = WEIGHTS[name]
    path = ROOT / "target/models" / filename
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected weights for {name}")
    state = torch.load(path, weights_only=True, map_location="cpu")
    model = ModelLoader().load_from_state_dict(state).eval().cuda().half()
    if model.scale != 4:
        raise ValueError("Expected 4x model")
    return model


@torch.inference_mode()
def encode(frames, output, method):
    model = load_model(method) if method in WEIGHTS else None
    size = "2560x1920" if model else "640x480"
    tmp = output.with_suffix(".tmp.mp4")
    cmd = FF + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", size, "-r", "25", "-i", "-"]
    if method == "bicubic":
        cmd += ["-vf", "scale=2560:1920:flags=bicubic"]
    cmd += ["-an", "-c:v", "libx264", "-threads", "6", "-preset", "veryfast", "-crf", "14",
            "-g", "12", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)]
    with sp.Popen(cmd, stdin=sp.PIPE) as encoder:
        with encoder.stdin:
            for frame in frames:
                if model:
                    x = frame.permute(2, 0, 1).contiguous().cuda().half()[None] / 255
                    y = model(x)[0]
                    if not torch.isfinite(y).all():
                        raise ValueError("Non-finite model output")
                    frame = (y.clamp(0, 1)*255).round().byte().permute(1, 2, 0).cpu()
                encoder.stdin.write(frame.numpy().tobytes())
        if encoder.wait():
            raise RuntimeError("FFmpeg encoding failed")
    tmp.replace(output)
    print(output, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("--bin", type=Path, default=ROOT / "target/debug")
    parser.add_argument("--only", choices=["original", "bicubic", *WEIGHTS])
    args = parser.parse_args()
    for clip, (file, start, extra) in CLIPS.items():
        methods = [m for m in ("original", "bicubic", "real", extra) if not args.only or m == args.only]
        if not methods:
            continue
        source = args.game / "DATA/WOFIP" / file
        raw = sp.check_output(FF + ["-i", str(source), "-ss", str(start), "-an", "-frames:v", "75",
                                   "-vf", "fps=25", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
        frames = torch.frombuffer(bytearray(raw), dtype=torch.uint8).view(75, 480, 640, 3)
        dest = args.bin / "video-cache" / clip
        dest.mkdir(parents=True, exist_ok=True)
        for method in methods:
            encode(frames, dest / (method + ".mp4"), method)


if __name__ == "__main__":
    main()
