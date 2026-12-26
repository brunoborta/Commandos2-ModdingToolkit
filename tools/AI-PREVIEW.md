# Local AI previews

The optional preview uses a local cache. No game files or model weights are
distributed here. The viewer generates them for any 640 × 480 menu layer. The
script below targets frame 0 of DATA/MENUS/VIDEOOPTS.GRL. Use original archives from your own installation.
Review the model authors' terms before using or distributing results.

From the repo root, after building both debug binaries, run in PowerShell:

    uv venv target/ai-env --python 3.13
    uv pip install --python target/ai-env/Scripts/python.exe torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu128
    uv pip install --python target/ai-env/Scripts/python.exe spandrel==0.4.2
    New-Item -ItemType Directory -Force target/models
    gh release download v0.1.0 -R xinntao/Real-ESRGAN -p RealESRGAN_x4plus.pth -D target/models
    gh release download v0.0 -R JingyunLiang/SwinIR -p 002_lightweightSR_DIV2K_s64w8_SwinIR-S_x4.pth -D target/models
    curl.exe -fL https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.pth -o target/models/UltraSharp.pth
    target/ai-env/Scripts/python.exe tools/preview_ai.py "$pck"

Set $pck to DATA.PCK as shown in README.md. For a single model use --only real,
--only swinir or --only ultra. The script validates weight hashes before loading.
For a release build, use --bin target/release with both executables there.
The cache lives next to the executable under preview-cache/<source RGBA SHA256>.
These PNGs are intermediate network predictions. Only the viewer overlays the
protected text and control areas. Reopen the archive after generating the cache.

Select Compare and drag the central handle or switch to Side by side. The
native model output is 2560 × 1920. At 1080p and 2160p the viewer resamples
to 1440 × 1080 and 2880 × 2160 respectively. Select 4× zoom and 1920p
for pixel-level inspection. Original uses source pixels, Bicubic uses the
existing display filter. The models infer detail and may introduce artifacts.
Only VIDEOOPTS also keeps its label areas from the source.
