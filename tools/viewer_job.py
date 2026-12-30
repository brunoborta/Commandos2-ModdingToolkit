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
    "anime": RELEASES + "v0.2.5.0/realesr-animevideov3.pth",
    "general": RELEASES + "v0.2.5.0/realesr-general-x4v3.pth",
    "swinir": "https://github.com/JingyunLiang/SwinIR/releases/download/v0.0/002_lightweightSR_DIV2K_s64w8_SwinIR-S_x4.pth",
    "ultra": "https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.pth",
    "ultra2": "https://huggingface.co/Kim2091/UltraSharpV2/resolve/main/4x-UltraSharpV2.safetensors",
}


def models(job, process=None):
    """The entries of URLS that a job needs"""
    if job == "video":
        return [process] if process in URLS else []
    return {"menus": ["general", "swinir"], "pointer": ["ultra2"], "hud": ["real", "ultra2"], "videos": ["anime", "general", "real"]}.get(job, [job])


def weights(job):
    from preview_video import WEIGHTS
    from preview_ai import MODELS
    filename, digest = WEIGHTS.get(job) or MODELS[job]
    return ROOT / "target/models" / filename, digest


def install(job, process):
    if not PYTHON.is_file():
        print("Creating an isolated Python environment…")
        sp.run([sys.executable, "-m", "venv", str(ENV)], check=True)
    pip = [str(PYTHON), "-m", "pip", "install", "--no-input", "--disable-pip-version-check"]
    if sp.run([str(PYTHON), "-c", "import pip"], stderr=sp.DEVNULL).returncode:
        sp.run([str(PYTHON), "-m", "ensurepip"], check=True)
    sp.run(pip + ["torch==2.8.0", "torchvision==0.23.0",
                  "--index-url", "https://download.pytorch.org/whl/cu128"], check=True)
    # msvc-runtime: PyTorch needs the Visual C++ files, which a PC without them does not have
    sp.run(pip + ["spandrel==0.4.2", "msvc-runtime==14.51.36231"], check=True)
    if job in ("menus", "pointer", "hud", "video", "videos"):
        sp.run(pip + ["opencv-python-headless==5.1.0.95"], check=True)
    if models(job, process):
        extra = ["--process", process] if process else []
        sp.run([str(PYTHON), "-E", "-s", "-u", "-X", "utf8", __file__, job, "--weights", *extra], check=True)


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
    movie = args.job in ("video", "videos")
    copying = args.mode == "install"
    if movie and not copying:
        for tool in ("ffmpeg", "ffprobe"):
            if not shutil.which(tool):
                raise RuntimeError(f"Install FFmpeg with {tool} on PATH and restart the viewer.")
        encoders = sp.check_output(["ffmpeg", "-hide_banner", "-encoders"])
        for codec in (b"wmv2", b"libx264"):
            if codec not in encoders:
                raise RuntimeError("FFmpeg needs " + codec.decode())
    if not all(weights(model)[0].is_file() for model in models(args.job, args.process)):
        raise RuntimeError("Missing model. Enable Install requirements and retry.")
    if movie and not copying and args.process != "bicubic":
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("This process requires a CUDA-enabled NVIDIA GPU.")
    if args.job == "menus" or movie:
        script = ROOT / "tools/hd-menus" / ("build.py" if args.job == "menus" else "videos.py")
        cmd = [sys.executable, "-E", "-s", "-u", "-X", "utf8", script, args.game]
        if args.job == "menus":
            cmd += ["--bin", args.bin]
        if args.job == "video":
            cmd += ["--cache", args.bin / "video-cache", "--only", args.video]
            cmd += ["--process", args.process, "--mode", args.mode]
        sys.exit(sp.run(cmd).returncode)
    if args.job in ("pointer", "hud"):
        script = ROOT / "tools" / f"hd-{args.job}" / f"{args.job}.py"
        sys.exit(sp.run([sys.executable, "-E", "-s", "-u", "-X", "utf8", script, args.game]).returncode)
    from preview_ai import generate_preview
    print("Loading selected image and model…")
    generate_preview(sys.stdin.buffer.read(), args.bin, ROOT / "target/models", args.job)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", choices=["real", "swinir", "ultra", "menus", "pointer", "hud", "video", "videos"])
    parser.add_argument("--video")
    parser.add_argument("--process")
    parser.add_argument("--mode")
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--weights", action="store_true")
    parser.add_argument("--bin", type=Path)
    parser.add_argument("--game", type=Path)
    args = parser.parse_args()
    try:
        if args.setup:
            install(args.job, args.process)
        elif args.weights:
            for model in models(args.job, args.process):
                download(model)
        else:
            generate(args)
    except ImportError as error:
        sys.exit(f"{error}. Enable Install requirements and retry.")
    except Exception as error:
        sys.exit(str(error))
