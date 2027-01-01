# Changelog

## [0.2.2] - 2027-01-01

### Changed
- The test build of #5 shows the saving screen also with HDMenus=0.

### Removed
- The test builds of #4 and #6: they are in ModernPatch now.

## [0.2.1] - 2026-12-30

### Changed
- Installing another test build first removes the whole previous one, with its HD files and log, and
  returns what you had before the first. Nothing of the previous one is left.

### Fixed
- The game did not start after trying the WASD or ESDF keys of #2 and going back to ModernPatch
  without them. "Back to how it was", and installing another test build, now return the keys that
  you had before.

## [0.2.0] - 2026-12-30

### Added
- Finds the game by itself, in any Steam library and in GOG, and lists the copies found by name:
  Steam, Steam's Legacy Version or GOG.
- Remembers the last game folder used.
- The Test PRs tab says which copy of the game its buttons change.

## [0.1.1] - 2026-12-30

### Added
- HD main menu with the Multiplayer button, for the original 2001 version of the game (GOG).

### Changed
- The HD menus can be generated from the original 2001 version (GOG), and their test build (#9)
  also works in it.

## [0.1.0] - 2026-12-30

First release.

### Added
- A zip that runs on any Windows PC, without installing or compiling anything first. Generating
  needs an NVIDIA card in practice.
- Viewer for the pictures in DATA.PCK, with AI previews of the menu layers.
- HD menus, videos, mouse pointers and interface for ModernPatch, generated from your own copy
  of the game and installed in it.
- Test PRs tab: installs a build of each open pull request of ModernPatch, one at a time, and
  returns your own copy afterwards.
