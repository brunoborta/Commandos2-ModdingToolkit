# Commandos 2 Modding Toolkit

Made to help generate HD artwork for the menus of the classic Commandos 2, to use with
[ModernPatch](https://github.com/TweenzY-Y/Commandos2-ModernPatch). It reads the pictures and
videos of your own copy of the game, enlarges them with AI models and draws the texts and
buttons again in 1920x1080. It never changes the game's own files.

It has a desktop viewer for the game's art, which also generates and installs the HD files,
a CLI with the same Rust decoder, and [the scripts that draw the menus](tools/hd-menus/README.md).

No game pictures, sounds or videos are bundled: use your own local installation. The only
content of the game here is the text that opens nine of the missions, copied in
tools/hd-menus/history.py because the game only has it as part of pictures. Those texts
belong to the owners of Commandos 2. The HD Remaster has a different format.

## Ready to use

Extract Commandos2-ModdingToolkit.zip to a folder with a short path, such as C:\C2Toolkit, and
start Commandos2-ModdingToolkit.exe. Nothing else has to be installed: Install requirements
downloads Python, PyTorch and the models into that folder, several GB the first time. Generating
needs an NVIDIA card in practice: with the processor alone it takes hours.

The Test PRs tab installs a build of ModernPatch for each of its open pull requests, one at a
time, and generates the HD files that it needs. Back to how it was returns your own copy.

To make the zip, with a checkout of ModernPatch beside this one:

    powershell -ExecutionPolicy Bypass -File test-builds.ps1 -Patch ..\Commandos2-ModernPatch
    powershell -ExecutionPolicy Bypass -File package.ps1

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
after any UI change. The viewer finds the game in the Steam libraries and in
the GOG folders, shows the copies in a list at the top, and remembers the last one used. Choose
Open archive or Game folder for one that is elsewhere. Menus filters DATA/MENUS;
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
- Video Remaster: renders any of the game's 16 videos with the process you choose
  and installs it in the game. See [Video Remaster](#video-remaster).
- HD Menus: Generate all menus builds every redesigned screen and installs them
  in Commandos2-ModernPatch\hd, for a ModernPatch build with HD menus. It takes
  about 8 minutes on an RTX 4070 Ti and waits for the game to be closed.
  Generate pointers enlarges the arrow and the other 560 mouse pointers with
  UltraSharp V2, in 2 minutes, for a ModernPatch build with HD pointers, which shows
  them at the size of the interface. Delete Commandos2-ModernPatch\hd\pointer.bin to
  return to the original ones.
  Generate interface enlarges the panels, buttons, items, backpack and notebook of the
  missions with UltraSharp V2 (the portraits mixed with Real-ESRGAN) and writes their
  letters with sharp fonts, in 2 minutes, for a ModernPatch build with an HD interface.
  Delete hud.bin and text.bin in Commandos2-ModernPatch\hd to return to the original.
  The tab also shows the installed screens.

Check Install requirements the first time to set up target/ai-env and download the
models. A viewer built from the checkout needs Python 3.13 on PATH for it and has to stay
inside the checkout: it runs the scripts in tools. Only one render runs at a time. The scripts below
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

Select one of the 16 videos and a process:

- Enlarge only: no AI. The default for the two with wartime footage.
- AnimeVideo v3: clean outlines, a little drawn. The default for the others.
- Real-ESRGAN general v3: keeps more of the texture, about as fast.
- Real-ESRGAN x4plus: the most detail and about 10 times slower. It handles each
  frame on its own, so look for flicker while it plays.

Try 5 seconds renders a piece from the middle and Render whole video all of it, while
the picture shows the frames as they are made. Then drag the divider to compare with the
original, or with another process, during playback, frame steps or fullscreen. The right
side is made from the very file for the game: 1440x1080, or 1920x720 for the wide
mission scenes. A sample's sound is encoded again. The whole video keeps the original's.

Install in the game copies the whole render to Commandos2-ModernPatch\hd\videos, for a
ModernPatch build with HD videos, and waits for the game to be closed. The tags in the
list are the processes of the installed ones. Render and install all 16 repeats those,
or the defaults, and takes about 3 minutes with the defaults on an RTX 4070 Ti. Delete
that folder to return to the original videos, which are never changed.

It needs FFmpeg with libx264 on PATH and, except for Enlarge only, an NVIDIA card.
Renders stay in video-cache beside the executable. The command line is in
[HD menus](tools/hd-menus/README.md).

### Masters of the two openings

tools/render_intros.py makes 2560x1920 masters of Pyro Studios and Summer 1940 in MKV,
with the original WMA packets, and in MP4, outside the viewer. From the repository root:

    $game = 'C:\Program Files (x86)\Steam\steamapps\common\Commandos 2 Men of Courage'
    target/ai-env/Scripts/python.exe tools/render_intros.py "$game"

Files go to video-cache/full. No game files are modified.

## License

MIT, see [LICENSE](LICENSE). The format reader is based on CommDevToolkit, under the BSD
license in [CMDT-LICENSE.txt](CMDT-LICENSE.txt), and the font of the menus is under the SIL
Open Font License in [OFL.txt](tools/hd-menus/fonts/OFL.txt), like those of the interface, in
[tools/hd-hud/fonts](tools/hd-hud/fonts). The MIT license does not cover the texts
of the game. This is a fan project, not affiliated with the owners of Commandos 2.
