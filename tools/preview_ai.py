"""Cache local 4x model predictions for the classic video options preview."""
from pathlib import Path
import argparse
import hashlib
import subprocess
import torch
import torch.nn.functional as F
import torchvision.io as io
from spandrel import ModelLoader

MODELS = {
    "swinir": ("002_lightweightSR_DIV2K_s64w8_SwinIR-S_x4.pth",
               "09fad24e32ae62722e1a055efde9921328f4137981bab0a42a4a3a806306c58e"),
    "real": ("RealESRGAN_x4plus.pth",
             "4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1"),
    "ultra": ("UltraSharp.pth",
              "a5812231fc936b42af08a5edba784195495d303d5b3248c24489ef0c4021fe01"),
}


def model_input(rgba):
    # Hide saturated label colors from the network. The viewer overlays the
    # untouched source labels and their margins after display resampling.
    r, g, b, alpha = rgba.int().unbind(-1)
    protected = (alpha != 255) | ((r == 255) & (g + b == 255))
    rgb = rgba[..., :3].permute(2, 0, 1).float()[None] / 255
    valid = (~protected)[None, None].float()
    for size in (5, 15, 41, 101):
        if valid.all():
            break
        pool = lambda x: F.avg_pool2d(x, size, 1, size // 2)
        weight = pool(valid)
        rgb = torch.where(valid.bool(), rgb, pool(valid * rgb) / weight.clamp_min(1e-8))
        valid = (weight > 0).float()
    return rgb.contiguous()


@torch.inference_mode()
def predict(model, x):
    # Overlapping context keeps attention memory bounded on consumer GPUs.
    out = torch.empty(3, 1920, 2560)
    for y in range(0, 480, 160):
        for x0 in range(0, 640, 160):
            top, left = max(0, y-32), max(0, x0-32)
            tile = x[:, :, top:y+192, left:x0+192].contiguous()
            pred = model(tile)[0]
            print(f"Tile {y//160*4+x0//160+1}/12", flush=True)
            a, b = 4*(y-top), 4*(x0-left)
            out[:, 4*y:4*y+640, 4*x0:4*x0+640] = pred[:, a:a+640, b:b+640].cpu()
    if not torch.isfinite(out).all():
        raise ValueError("Non-finite model output")
    return (out.clamp(0, 1)*255).round().byte()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("--bin", type=Path, default=Path("target/debug"))
    parser.add_argument("--models", type=Path, default=Path("target/models"))
    parser.add_argument("--only", choices=MODELS)
    args = parser.parse_args()
    raw = subprocess.check_output([args.bin / "commandos.exe", "rgba", args.archive,
                                   "DATA/MENUS/VIDEOOPTS.GRL", "0"])
    generate_preview(raw, args.bin, args.models, args.only)


def generate_preview(raw, output, models, only):
    if len(raw) != 640*480*4:
        raise ValueError("Unexpected video menu dimensions")
    key = hashlib.sha256(raw).hexdigest()
    dest = output / "preview-cache" / key
    dest.mkdir(parents=True, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(torch.cuda.get_device_name() if device=="cuda" else "CPU", key, flush=True)
    x = model_input(torch.frombuffer(bytearray(raw), dtype=torch.uint8).view(480,640,4)).to(device)
    for name, (filename, digest) in MODELS.items():
        if only and name != only:
            continue
        path = models / filename
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected weights for {name}")
        state = torch.load(path, map_location="cpu", weights_only=True)
        model = ModelLoader().load_from_state_dict(state).eval().to(device)
        if model.scale != 4:
            raise ValueError("Expected a 4x model")
        pixels = predict(model, x)
        tmp = dest / (name + ".tmp")
        io.write_png(pixels, str(tmp))
        tmp.replace(dest / (name + ".png"))
        print(name, model.architecture.name, tuple(pixels.shape), flush=True)
        del model, state


if __name__ == "__main__":
    main()
