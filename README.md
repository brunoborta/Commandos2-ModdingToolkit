# Commandos 2 Modding Toolkit

Read-only tools for classic Commandos 2 PCK archives. The desktop viewer
uses the same Rust decoder as the CLI. No game files are bundled. Use
your own local installation. The HD Remaster has a different format.

## Desktop viewer

On Windows install Rust stable (MSVC), Visual Studio C++ Build Tools, the
Windows SDK, WebView2 and Node 24. From the repository root in PowerShell:

    npm.cmd --prefix apps/asset-viewer ci
    npm.cmd --prefix apps/asset-viewer run build
    cargo build --locked -p asset-viewer
    cargo build --locked --bin commandos
    .\target\debug\asset-viewer.exe

For a standalone optimized executable, add --release to cargo build and
look in target/release. Rebuild the frontend before compiling the desktop app
after any UI change. The viewer tries Steam's default Windows location.
Choose Open archive to select DATA.PCK elsewhere. Menus filters DATA/MENUS;
All GRL includes other image galleries. Filter by path, select a frame,
and use Fit or 1×/2×/4×. Arrow keys move between frames with a control focused.
The grid exposes transparent pixels. XY shows the stored center values.

The app reads the archive index and holds one gallery at a time. It displays
individual sprites and backgrounds. The executable supplies hit boxes, live
labels and menu behavior separately. Scaling a preview does not change the game.

## Generating from the viewer

Each tab generates its own files, with the progress next to the button:

- Assets: Generate preview upscales the selected 640 × 480 menu layer with the
  chosen model. Save PNG exports the picture on screen.
- Video Remaster: Generate movie renders the selected opening movie. It needs
  FFmpeg on PATH, and Pyro Studios also needs an NVIDIA card.
  Install all 16 in the game renders every video of the game, the mission scenes
  included, and installs them for a ModernPatch build with HD videos. It needs
  FFmpeg and an NVIDIA card, takes about 3 minutes and waits for the game to be closed.
- HD Menus: Generate all menus builds every redesigned screen and installs them
  in Commandos2-ModernPatch\hd, for a ModernPatch build with HD menus. It takes
  about 3 minutes on an RTX 4070 Ti and waits for the game to be closed.
  The tab also shows the installed screens.

Check Install requirements the first time to set up target/ai-env (needs Python
3.13 on PATH) and download the models. Keep the viewer inside the checkout: it
runs the scripts in tools. Only one render runs at a time. The scripts below
still work on their own.

## Menu comparisons

Choose a 640 × 480 layer in DATA/MENUS. Original shows its decoded pixels.
HD scales the image at 4:3 and Compare synchronizes both views. The
VIDEOOPTS test layer is distinct from OPTIONS.GRL, the menu shown by the
Steam game. Use OPTIONS.GRL → Options to inspect that background.

Optional [local AI previews](tools/AI-PREVIEW.md) add model selectors and
a draggable divider. No weights or cached results are bundled.

## CLI

    cargo test --locked
    cargo build --locked --bin commandos
    $pck = 'C:\Program Files (x86)\Steam\steamapps\common\Commandos 2 Men of Courage\DATA.PCK'
    .\target\debug\commandos.exe list $pck DATA/MENUS/
    .\target\debug\commandos.exe inspect $pck VIDEOOPTS.GRL
    .\target\debug\commandos.exe verify $pck

The list and inspect filters match parts of archive paths, case-insensitively.
verify decodes matches in memory, stopping at the first error. rgba takes an
exact archive path and zero-based frame number and writes binary RGBA8 to
stdout. Use a binary-safe pipe such as Python subprocess, since Windows
PowerShell 5 text redirection can corrupt bytes.

## Compatibility checks

The reference implementation is [CommDevToolkit](https://github.com/IanusInferus/cmdt/tree/fe69eff/Src/FileSystem/Comm2).
See CMDT-LICENSE.txt for the BSD notice. Keep it with redistributed builds.
The Rust reader targets GFRL version 100 and classic PCK directories.
It skips empty frames, interprets names as Windows-1252 and preserves
transparent pixels as zero RGBA. No GIF conversion is involved.

For an optional independent pixel check, compile tools/Reference.vb as a
.NET Framework console app referencing CMDT FileSystem.dll and its dependencies
with Option Infer enabled. Run it beside a menus directory containing the
original DATA/MENUS/*.GRL extracted locally with CMDT. Save its stdout as
ASCII reference.txt, then run from the project root:

    python tools/compare.py target/debug/commandos.exe "$pck" path/to/reference.txt

On the tested Steam install, verify decoded 544 galleries and 3,499 frames
(85,411,485 pixels). SHA-256 matched the CMDT RGBA output for all 151 menu
frames across 22 galleries. Other game builds and galleries outside this
subset have not been compared pixel by pixel.

## Video Remaster

Select Pyro Studios or Summer 1940. The left side shows the complete
640x480 source and the right side shows the 2560x1920 render. Drag the
divider or use the buttons above the picture to isolate either side.
Playback, seeking, frame steps and fullscreen apply to the pair.

The audio buttons below the timeline switch independently of the picture.
Original plays the WMA decoded from the Steam POP. MP4 plays the decoded
AAC from the render. Both use a shared Web Audio clock and volume setting.
The MKV master retains the WMA packets without re-encoding.

### Generate local files

Use FFmpeg with libx264 and libvpx-vp9 and the CUDA environment in
[AI preview](tools/AI-PREVIEW.md). Only the following model is needed
for the full movies. From the repository root in PowerShell run

    gh release download v0.2.5.0 -R xinntao/Real-ESRGAN -p realesr-animevideov3.pth -D target/models
    $game = 'C:\Program Files (x86)\Steam\steamapps\common\Commandos 2 Men of Courage'
    target/ai-env/Scripts/python.exe tools/render_intros.py "$game"

For existing renders, generate just the comparison files with

    target/ai-env/Scripts/python.exe tools/movie_references.py "$game"

Use --bin target/release for the release viewer. Files go to video-cache/full
beside the executable. Rendering supports --only pyro or --only history.
The Steam inputs under DATA/WOFIP are DATARO.pop (400 frames, AnimeVideo v3)
and DATALE00.pop (2225 frames, bicubic). Both retain 25 fps and 4:3.
The source references use lossless VP9. The 32-bit float WAVs allow
instant switching. The original reference includes 2051 samples of leading
silence at 22050 Hz for the first decoded WMA timestamp in these two files.
No game files are modified.
