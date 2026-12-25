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

## Menu comparisons

Choose a 640 × 480 layer in DATA/MENUS. Original shows its decoded pixels.
HD scales the image at 4:3 and Compare synchronizes both views. The default
VIDEOOPTS test layer is distinct from OPTIONS.GRL, the menu shown by the
Steam game. Use OPTIONS.GRL → Options to inspect that background.

Optional [local AI previews](tools/AI-PREVIEW.md) add model selectors and
a draggable divider for VIDEOOPTS. No weights or cached results are bundled.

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
