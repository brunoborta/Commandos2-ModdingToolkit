# HD menus for ModernPatch

Builds 1920x1080 versions of the main menu (with its moving palms), Options,
Sound Options, Game Options, Configure Controls, Missions, Load Game, Save Game, Medals, the menu
of a mission, the loading screens, the texts that open a mission, its torn photo, the results after it and the Players Menu, with
its message boxes, from an installed copy of the game, for a ModernPatch build
with HD menu support. No game pictures, model weights or finished art are
distributed here, and the game's own files are never changed.

The HD Menus tab of the asset viewer does all of this with a button. By hand:
set up the Python environment as in [AI preview](../AI-PREVIEW.md), build the
`commandos` CLI, then run from the repository root in PowerShell:

    uv pip install --python target/ai-env/Scripts/python.exe opencv-python-headless==5.1.0.95
    gh release download v0.2.5.0 -R xinntao/Real-ESRGAN -p realesr-general-x4v3.pth -D target/models
    gh release download v0.0 -R JingyunLiang/SwinIR -p 002_lightweightSR_DIV2K_s64w8_SwinIR-S_x4.pth -D target/models
    $game = 'C:\Program Files (x86)\Steam\steamapps\common\Commandos 2 Men of Courage'
    target/ai-env/Scripts/python.exe tools/hd-menus/build.py "$game"

The pack goes to `Commandos2-ModernPatch\hd` in the game folder. Use --out for
another folder and --device cpu to do without the graphics card. Delete the
`hd` folder to return to the original menus.

The videos are a separate step, which needs FFmpeg on PATH, an NVIDIA card and
the AnimeVideo v3 model (Render and install all 16, in the viewer's Video Remaster tab):

    gh release download v0.2.5.0 -R xinntao/Real-ESRGAN -p realesr-animevideov3.pth -D target/models
    target/ai-env/Scripts/python.exe tools/hd-menus/videos.py "$game"

They go to `Commandos2-ModernPatch\hd\videos`: 1440x1080 for the 4:3 ones and
1920x720 for the mission scenes, which are wide. Add `--only DATARO` for a single one
and `--process` for bicubic, anime, general or real; `processes.json` keeps the choice.
Delete that folder to return to the original videos.

The build stops without writing anything if a source image or a model is not
the expected one. Only the art of the English Steam and GOG versions is known so far. The random
generators have fixed seeds: on one PC the same device gives the same files,
and CPU and CUDA results differed by at most 1 level out of 255 per channel.

- `background.py` removes the lettering, extends the picture to 16:9 and
  upscales it with two models.
- `screens.py` draws the controls and writes the bitmaps and `layout.ini`.
- `mainmenu.py` decodes the animated main menu, widens and upscales it, with and without the
  Multiplayer button that the original 2001 version (GOG) has, and
  writes its frames to `anim.bin` (about 48 MB).
- `controls.py` draws Configure Controls: a picture per commando, the key caps as
  separate pieces and a copy of the game's default key mapping, for ModernPatch's test.
- `players.py` moves the Players Menu's photos to the screen's edges, around a wide list,
  and draws the message boxes, which ModernPatch shows over any HD menu.
- `missions.py` stretches the Missions map around a wide list and cuts out the insignias of the ranks.
- `loadgame.py` widens the Load Game and Save Game screens around their emblem.
- `medals.py` moves the ten places of the Medals board apart and cuts out the medal.
- `loading.py` draws the screen of the burning fuse and the pictures of the missions, which gain colour with the progress.
- `results.py` draws the screens after a mission: completed, its results and the medal, or failed.
- `history.py` writes the text that opens a mission beside the picture of its loading screen, which goes dark towards it.
  The game only has these texts as part of the pictures, so they are copied in the script.
- `credits.py` enlarges the nine pages of the credits and makes the table wider.
- `back.py` draws the BACK button, which ModernPatch puts on the screens that the game only leaves with Esc.
- `photos.py` draws the desk and the torn photo of each mission, piece by piece. The places of the pieces come from the
  mission's file.
- `ingame.py` draws the menu opened with Esc in a mission and its options.
- `videos.py` upscales the videos with the chosen process, by default AnimeVideo v3 and
  plain enlarging for the two with wartime footage, and encodes them as WMV 8 with the original sound.
- `build.py` runs the steps and installs the result.

The lettering uses Stardos Stencil, under the SIL Open Font License
(`fonts/OFL.txt`).
