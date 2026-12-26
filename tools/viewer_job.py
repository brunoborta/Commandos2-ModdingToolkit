"""Fixed entry points for the viewer. Keep all output outside the game."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / "target/ai-env"
PYTHON = ENV / "Scripts/python.exe"
RELEASES = "https://github.com/xinntao/Real-ESRGAN/releases/download/"
URLS = {
    "real": RELEASES + "v0.1.0/RealESRGAN_x4plus.pth",
    "pyro": RELEASES + "v0.2.5.0/realesr-animevideov3.pth",
    "general": RELEASES + "v0.2.5.0/realesr-general-x4v3.pth",
    "swinir": "https://github.com/JingyunLiang/SwinIR/releases/download/v0.0/002_lightweightSR_DIV2K_s64w8_SwinIR-S_x4.pth",
    "ultra": "https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.pth",
}


def models(job):
    """The entries of URLS that a job needs"""
    if job in ("menus", "videos"):
        return ["general", "swinir"] if job == "menus" else ["pyro"]
    return [job] if job in URLS else []


def weights(job):
    from preview_video import WEIGHTS
    from preview_ai import MODELS
    filename, digest = WEIGHTS["anime"] if job == "pyro" else WEIGHTS.get(job) or MODELS[job]
    return ROOT / "target/models" / filename, digest


def install(job):
    if not PYTHON.is_file():
        print("Creating an isolated Python environment…")
        sp.run([sys.executable, "-m", "venv", str(ENV)], check=True)
    pip = [str(PYTHON), "-m", "pip", "install", "--no-input", "--disable-pip-version-check"]
    if sp.run([str(PYTHON), "-c", "import pip"], stderr=sp.DEVNULL).returncode:
        sp.run([str(PYTHON), "-m", "ensurepip"], check=True)
    sp.run(pip + ["torch==2.8.0", "torchvision==0.23.0",
                  "--index-url", "https://download.pytorch.org/whl/cu128"], check=True)
    sp.run(pip + ["spandrel==0.4.2"], check=True)
    if job in ("menus", "videos"):
        sp.run(pip + ["opencv-python-headless==5.1.0.95"], check=True)
    if models(job):
        sp.run([str(PYTHON), "-E", "-s", "-u", "-X", "utf8", __file__, job, "--weights"], check=True)


def download(job):
    path, digest = weights(job)
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading and verifying", path.name)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        target = Path(tmp) / path.name
        with urllib.request.urlopen(URLS[job], timeout=90) as response, target.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError("Model checksum mismatch. Download discarded.")
        target.replace(path)


def generate(args):
    print("Checking requirements…")
    movie = args.job in ("pyro", "history", "videos")
    if movie:
        for tool in ("ffmpeg", "ffprobe"):
            if not shutil.which(tool):
                raise RuntimeError(f"Install FFmpeg with {tool} on PATH and restart the viewer.")
        encoders = sp.check_output(["ffmpeg", "-hide_banner", "-encoders"])
        for codec in (b"wmv2",) if args.job == "videos" else (b"libx264", b"libvpx-vp9", b"aac"):
            if codec not in encoders:
                raise RuntimeError("FFmpeg needs " + codec.decode())
    if not all(weights(model)[0].is_file() for model in models(args.job)):
        raise RuntimeError("Missing model. Enable Install requirements and retry.")
    if movie:
        if args.job != "history":
            import torch
            if not torch.cuda.is_available():
                raise RuntimeError("AnimeVideo v3 requires a CUDA-enabled NVIDIA GPU.")
    if args.job in ("menus", "videos"):
        script = ROOT / "tools/hd-menus" / ("build.py" if args.job == "menus" else "videos.py")
        cmd = [sys.executable, "-E", "-s", "-u", "-X", "utf8", script, args.game]
        sys.exit(sp.run(cmd + (["--bin", args.bin] if args.job == "menus" else [])).returncode)
    if movie:
        from render_intros import render
        print("Preparing movie…")
        render(args.game, args.bin / "video-cache/full", args.job)
    else:
        from preview_ai import generate_preview
        print("Loading selected image and model…")
        generate_preview(sys.stdin.buffer.read(), args.bin, ROOT / "target/models", args.job)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", choices=["real", "swinir", "ultra", "pyro", "history", "menus", "videos"])
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--weights", action="store_true")
    parser.add_argument("--bin", type=Path)
    parser.add_argument("--game", type=Path)
    args = parser.parse_args()
    try:
        if args.setup:
            install(args.job)
        elif args.weights:
            for model in models(args.job):
                download(model)
        else:
            generate(args)
    except ImportError as error:
        sys.exit(f"{error}. Enable Install requirements and retry.")
    except Exception as error:
        sys.exit(str(error))
