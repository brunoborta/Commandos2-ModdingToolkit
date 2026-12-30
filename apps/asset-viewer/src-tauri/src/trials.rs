//! Test builds of ModernPatch, one for each open pull request. package.ps1 puts them in builds\.
//! What the player had is moved to a folder beside it, and comes back with restore.
use crate::generation::root;
use serde::{Deserialize, Serialize};
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use tauri::{AppHandle, Manager};

const FOLDER: &str = "Commandos2-ModernPatch";
const BEFORE: &str = "Commandos2-ModernPatch-before-test";
const PARTS: [&str; 4] = [
    "ddraw.dll",
    "Commandos2-ModernPatch.ini",
    "Commandos2-ModernPatch.log",
    FOLDER,
];
const MARK: &str = "test-build.txt";
/// The key mapping, and where #2 keeps the player's own one while its presets are in use.
/// They are outside the patch, and the game does not start with those presets without #2.
const KEYS: [&str; 2] = ["MAPEADOINPUT.MSB", "MAPEADOINPUT-OWN.MSB"];
/// Their copies, in BEFORE
const KEPT: &str = "keys";

#[derive(Serialize, Deserialize)]
pub struct Trial {
    /// Number of the pull request and name of its folder in builds
    id: String,
    title: String,
    /// What to try in the game
    hint: String,
    /// What generate has to make for it; empty if nothing
    job: String,
}

#[derive(Serialize)]
pub struct Trials {
    builds: Vec<Trial>,
    installed: Option<String>,
}

fn installed(game: &Path) -> Option<String> {
    let id = fs::read_to_string(game.join(FOLDER).join(MARK)).ok()?;
    Some(id.trim().to_owned())
}

fn copy_folder(from: &Path, to: &Path) -> io::Result<()> {
    fs::create_dir_all(to)?;
    for entry in fs::read_dir(from)? {
        let entry = entry?;
        let target = to.join(entry.file_name());
        if entry.file_type()?.is_dir() {
            copy_folder(&entry.path(), &target)?;
        } else {
            fs::copy(entry.path(), target)?;
        }
    }
    Ok(())
}

/// Moves the parts of the patch that exist. If one cannot be moved, the others go back.
fn move_parts(from: &Path, to: &Path) -> io::Result<()> {
    let mut moved = Vec::new();
    for part in PARTS {
        if !from.join(part).exists() {
            continue;
        }
        if let Err(e) = fs::rename(from.join(part), to.join(part)) {
            for part in moved {
                let _ = fs::rename(to.join(part), from.join(part));
            }
            return Err(e);
        }
        moved.push(part);
    }
    Ok(())
}

fn keep_keys(before: &Path, keys: &Path) -> io::Result<()> {
    let kept = before.join(KEPT);
    fs::create_dir(&kept)?;
    for file in KEYS {
        if keys.join(file).is_file() {
            fs::copy(keys.join(file), kept.join(file))?;
        }
    }
    Ok(())
}

/// Nothing if an older toolkit installed the test build: it did not keep them.
fn return_keys(before: &Path, keys: &Path) -> io::Result<()> {
    let kept = before.join(KEPT);
    if !kept.is_dir() {
        return Ok(());
    }
    for file in KEYS {
        if kept.join(file).is_file() {
            fs::copy(kept.join(file), keys.join(file))?;
        } else if keys.join(file).is_file() {
            fs::remove_file(keys.join(file))?;
        }
    }
    Ok(())
}

fn blocked(e: io::Error) -> String {
    format!("Close Commandos 2 and try again. {e}")
}

fn install(build: &Path, id: &str, game: &Path, keys: &Path) -> Result<(), String> {
    if !game.is_absolute() || !game.join("DATA.PCK").is_file() {
        return Err("Select the Commandos 2 folder containing DATA.PCK.".into());
    }
    if !build.join("ddraw.dll").is_file() {
        return Err("This copy of the toolkit has no test builds.".into());
    }
    // Always from what the player had, so that nothing of another test build is left.
    if installed(game).is_some() {
        restore(game, keys)?;
    }
    let before = game.join(BEFORE);
    if before.exists() {
        return Err(format!(
            "{BEFORE} is already in the game folder, with an earlier copy of the patch. Move it elsewhere first."
        ));
    }
    fs::create_dir(&before).map_err(|e| e.to_string())?;
    if let Err(e) = keep_keys(&before, keys).and_then(|_| move_parts(game, &before)) {
        let _ = fs::remove_dir_all(before.join(KEPT));
        let _ = fs::remove_dir(&before);
        return Err(blocked(e));
    }
    // The mark first: from here on, restore knows what to do.
    let folder = game.join(FOLDER);
    fs::create_dir_all(&folder)
        .and_then(|_| fs::write(folder.join(MARK), id))
        .and_then(|_| copy_folder(build, game))
        .map_err(blocked)?;
    let own = before.join(PARTS[1]);
    if own.is_file() {
        fs::copy(own, game.join(PARTS[1])).map_err(|e| e.to_string())?;
    }
    Ok(())
}

fn restore(game: &Path, keys: &Path) -> Result<(), String> {
    if installed(game).is_none() {
        return Err("No test build is installed.".into());
    }
    // An open game keeps the DLL locked, so this fails before anything else changes.
    let dll = game.join(PARTS[0]);
    if dll.exists() {
        fs::remove_file(dll).map_err(blocked)?;
    }
    let before = game.join(BEFORE);
    return_keys(&before, keys).map_err(blocked)?;
    for file in &PARTS[1..3] {
        if game.join(file).exists() {
            fs::remove_file(game.join(file)).map_err(blocked)?;
        }
    }
    fs::remove_dir_all(game.join(FOLDER)).map_err(blocked)?;
    if before.exists() {
        move_parts(&before, game).map_err(blocked)?;
        if before.join(KEPT).exists() {
            fs::remove_dir_all(before.join(KEPT)).map_err(|e| e.to_string())?;
        }
        fs::remove_dir(before).map_err(|e| e.to_string())?;
    }
    Ok(())
}

#[tauri::command]
pub fn trials(game: PathBuf) -> Result<Trials, String> {
    let builds = match fs::read_to_string(root().join("builds/builds.json")) {
        Ok(text) => {
            serde_json::from_str(text.trim_start_matches('\u{feff}')).map_err(|e| e.to_string())?
        }
        Err(_) => Vec::new(),
    };
    Ok(Trials {
        builds,
        installed: installed(&game),
    })
}

/// Where the game keeps the player's keys: the Steam version in Documents, the 2001 one in its folder
fn keys_folder(app: &AppHandle, game: &Path) -> Result<PathBuf, String> {
    if !game.join("steam_api.dll").is_file() {
        return Ok(game.join("OUTPUT"));
    }
    let documents = app.path().document_dir().map_err(|e| e.to_string())?;
    Ok(documents.join(r"Commandos II\OUTPUT"))
}

#[tauri::command]
pub async fn install_trial(app: AppHandle, id: String, game: PathBuf) -> Result<(), String> {
    if id.is_empty() || !id.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'-') {
        return Err("Unknown build".into());
    }
    let keys = keys_folder(&app, &game)?;
    install(&root().join("builds").join(&id), &id, &game, &keys)
}

#[tauri::command]
pub async fn restore_trial(app: AppHandle, game: PathBuf) -> Result<(), String> {
    restore(&game, &keys_folder(&app, &game)?)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn folder(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("c2-trials-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(dir.join("game/DATA")).unwrap();
        fs::write(dir.join("game/DATA.PCK"), "game").unwrap();
        for id in ["2", "7"] {
            fs::create_dir_all(dir.join(id).join(FOLDER).join("cnc-ddraw")).unwrap();
            fs::write(dir.join(id).join("ddraw.dll"), id).unwrap();
            fs::write(dir.join(id).join(PARTS[1]), "default").unwrap();
            fs::write(dir.join(id).join(FOLDER).join("cnc-ddraw/ddraw.ini"), id).unwrap();
        }
        dir
    }
    fn read(path: PathBuf) -> String {
        fs::read_to_string(path).unwrap_or_default()
    }

    #[test]
    fn puts_back_what_the_player_had() {
        let dir = folder("own");
        let game = dir.join("game");
        fs::create_dir_all(game.join(FOLDER).join("hd")).unwrap();
        fs::write(game.join("ddraw.dll"), "own").unwrap();
        fs::write(game.join(PARTS[1]), "own options").unwrap();
        fs::write(game.join(FOLDER).join("hd/hud.bin"), "own hud").unwrap();

        install(&dir.join("2"), "2", &game, &dir.join("keys")).unwrap();
        assert_eq!(installed(&game).as_deref(), Some("2"));
        assert_eq!(read(game.join("ddraw.dll")), "2");
        assert_eq!(read(game.join(PARTS[1])), "own options");
        assert!(!game.join(FOLDER).join("hd").exists());

        // Another one: nothing of the first is left, and the copy is still what the player had.
        fs::write(game.join(PARTS[1]), "changed in the test").unwrap();
        fs::write(game.join(PARTS[2]), "log of the test").unwrap();
        fs::create_dir_all(game.join(FOLDER).join("hd")).unwrap();
        fs::write(game.join(FOLDER).join("hd/pointer.bin"), "made").unwrap();
        install(&dir.join("7"), "7", &game, &dir.join("keys")).unwrap();
        assert_eq!(read(game.join("ddraw.dll")), "7");
        assert_eq!(read(game.join(PARTS[1])), "own options");
        assert!(!game.join(PARTS[2]).exists());
        assert!(!game.join(FOLDER).join("hd").exists());
        fs::write(game.join(PARTS[2]), "log of the test").unwrap();

        restore(&game, &dir.join("keys")).unwrap();
        assert_eq!(installed(&game), None);
        assert_eq!(read(game.join("ddraw.dll")), "own");
        assert_eq!(read(game.join(PARTS[1])), "own options");
        assert_eq!(read(game.join(FOLDER).join("hd/hud.bin")), "own hud");
        assert!(!game.join(PARTS[2]).exists());
        assert!(!game.join(BEFORE).exists());
        assert!(restore(&game, &dir.join("keys")).is_err());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn leaves_a_game_without_the_patch_as_it_was() {
        let dir = folder("clean");
        let game = dir.join("game");
        install(&dir.join("2"), "2", &game, &dir.join("keys")).unwrap();
        assert_eq!(read(game.join(PARTS[1])), "default");
        restore(&game, &dir.join("keys")).unwrap();
        let mut left: Vec<_> = fs::read_dir(&game)
            .unwrap()
            .map(|e| e.unwrap().file_name())
            .collect();
        left.sort();
        assert_eq!(left, ["DATA", "DATA.PCK"]);
        assert!(install(&dir.join("2"), "2", &dir, &dir.join("keys")).is_err());
        assert!(install(&dir.join("9"), "9", &game, &dir.join("keys")).is_err());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn puts_back_the_keys() {
        let dir = folder("keys");
        let (game, keys) = (dir.join("game"), dir.join("keys"));
        let (map, own) = (keys.join(KEYS[0]), keys.join(KEYS[1]));
        fs::create_dir_all(&keys).unwrap();
        fs::write(&map, "own keys").unwrap();

        // #2 writes keys that a build without it cannot read.
        install(&dir.join("2"), "2", &game, &keys).unwrap();
        fs::write(&map, "wasd").unwrap();
        fs::write(&own, "own keys").unwrap();
        install(&dir.join("7"), "7", &game, &keys).unwrap();
        assert_eq!(read(map.clone()), "own keys");
        assert!(!own.exists());

        fs::write(&map, "esdf").unwrap();
        restore(&game, &keys).unwrap();
        assert_eq!(read(map.clone()), "own keys");
        assert!(!game.join(BEFORE).exists());

        // Without a file the game uses its default keys.
        fs::remove_file(&map).unwrap();
        install(&dir.join("2"), "2", &game, &keys).unwrap();
        fs::write(&map, "wasd").unwrap();
        restore(&game, &keys).unwrap();
        assert!(!map.exists());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn leaves_the_keys_alone_if_an_older_toolkit_did_not_keep_them() {
        let dir = folder("older");
        let (game, keys) = (dir.join("game"), dir.join("keys"));
        fs::create_dir_all(&keys).unwrap();
        install(&dir.join("2"), "2", &game, &keys).unwrap();
        fs::remove_dir_all(game.join(BEFORE).join(KEPT)).unwrap();
        fs::write(keys.join(KEYS[0]), "own keys").unwrap();
        install(&dir.join("7"), "7", &game, &keys).unwrap();
        restore(&game, &keys).unwrap();
        assert_eq!(read(keys.join(KEYS[0])), "own keys");
        fs::remove_dir_all(dir).unwrap();
    }

    #[cfg(windows)]
    #[test]
    fn changes_nothing_while_the_game_is_open() {
        use std::os::windows::fs::OpenOptionsExt;
        let dir = folder("open");
        let game = dir.join("game");
        fs::write(game.join("ddraw.dll"), "own").unwrap();
        fs::write(game.join(PARTS[1]), "own options").unwrap();
        let lock = || {
            fs::OpenOptions::new()
                .read(true)
                .share_mode(1)
                .open(game.join("ddraw.dll"))
                .unwrap()
        };
        let open = lock();
        assert!(install(&dir.join("2"), "2", &game, &dir.join("keys")).is_err());
        assert_eq!(read(game.join(PARTS[1])), "own options");
        assert!(!game.join(BEFORE).exists());
        drop(open);
        install(&dir.join("2"), "2", &game, &dir.join("keys")).unwrap();
        let open = lock();
        assert!(restore(&game, &dir.join("keys")).is_err());
        assert_eq!(installed(&game).as_deref(), Some("2"));
        drop(open);
        restore(&game, &dir.join("keys")).unwrap();
        assert_eq!(read(game.join("ddraw.dll")), "own");
        fs::remove_dir_all(dir).unwrap();
    }
}
