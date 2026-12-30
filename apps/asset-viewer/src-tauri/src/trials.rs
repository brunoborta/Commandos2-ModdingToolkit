//! Test builds of ModernPatch, one for each open pull request. package.ps1 puts them in builds\.
//! What the player had is moved to a folder beside it, and comes back with restore.
use crate::generation::root;
use serde::{Deserialize, Serialize};
use std::fs;
use std::io;
use std::path::{Path, PathBuf};

const FOLDER: &str = "Commandos2-ModernPatch";
const BEFORE: &str = "Commandos2-ModernPatch-before-test";
const PARTS: [&str; 3] = ["ddraw.dll", "Commandos2-ModernPatch.ini", FOLDER];
const MARK: &str = "test-build.txt";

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

fn blocked(e: io::Error) -> String {
    format!("Close Commandos 2 and try again. {e}")
}

fn install(build: &Path, id: &str, game: &Path) -> Result<(), String> {
    if !game.is_absolute() || !game.join("DATA.PCK").is_file() {
        return Err("Select the Commandos 2 folder containing DATA.PCK.".into());
    }
    if !build.join("ddraw.dll").is_file() {
        return Err("This copy of the toolkit has no test builds.".into());
    }
    let before = game.join(BEFORE);
    if installed(game).is_none() {
        if before.exists() {
            return Err(format!(
                "{BEFORE} is already in the game folder, with an earlier copy of the patch. Move it elsewhere first."
            ));
        }
        fs::create_dir(&before).map_err(|e| e.to_string())?;
        if let Err(e) = move_parts(game, &before) {
            let _ = fs::remove_dir(&before);
            return Err(blocked(e));
        }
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

fn restore(game: &Path) -> Result<(), String> {
    if installed(game).is_none() {
        return Err("No test build is installed.".into());
    }
    // An open game keeps the DLL locked, so this fails before anything else changes.
    let dll = game.join(PARTS[0]);
    if dll.exists() {
        fs::remove_file(dll).map_err(blocked)?;
    }
    let ini = game.join(PARTS[1]);
    if ini.exists() {
        fs::remove_file(ini).map_err(blocked)?;
    }
    fs::remove_dir_all(game.join(FOLDER)).map_err(blocked)?;
    let before = game.join(BEFORE);
    if before.exists() {
        move_parts(&before, game).map_err(blocked)?;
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

#[tauri::command]
pub async fn install_trial(id: String, game: PathBuf) -> Result<(), String> {
    if id.is_empty() || !id.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'-') {
        return Err("Unknown build".into());
    }
    install(&root().join("builds").join(&id), &id, &game)
}

#[tauri::command]
pub async fn restore_trial(game: PathBuf) -> Result<(), String> {
    restore(&game)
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

        install(&dir.join("2"), "2", &game).unwrap();
        assert_eq!(installed(&game).as_deref(), Some("2"));
        assert_eq!(read(game.join("ddraw.dll")), "2");
        assert_eq!(read(game.join(PARTS[1])), "own options");
        assert!(!game.join(FOLDER).join("hd").exists());

        // Another one over it: what was generated meanwhile stays, and so does the copy.
        fs::create_dir_all(game.join(FOLDER).join("hd")).unwrap();
        fs::write(game.join(FOLDER).join("hd/pointer.bin"), "made").unwrap();
        install(&dir.join("7"), "7", &game).unwrap();
        assert_eq!(read(game.join("ddraw.dll")), "7");
        assert_eq!(read(game.join(FOLDER).join("hd/pointer.bin")), "made");

        restore(&game).unwrap();
        assert_eq!(installed(&game), None);
        assert_eq!(read(game.join("ddraw.dll")), "own");
        assert_eq!(read(game.join(PARTS[1])), "own options");
        assert_eq!(read(game.join(FOLDER).join("hd/hud.bin")), "own hud");
        assert!(!game.join(FOLDER).join("hd/pointer.bin").exists());
        assert!(!game.join(BEFORE).exists());
        assert!(restore(&game).is_err());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn leaves_a_game_without_the_patch_as_it_was() {
        let dir = folder("clean");
        let game = dir.join("game");
        install(&dir.join("2"), "2", &game).unwrap();
        assert_eq!(read(game.join(PARTS[1])), "default");
        restore(&game).unwrap();
        let mut left: Vec<_> = fs::read_dir(&game)
            .unwrap()
            .map(|e| e.unwrap().file_name())
            .collect();
        left.sort();
        assert_eq!(left, ["DATA", "DATA.PCK"]);
        assert!(install(&dir.join("2"), "2", &dir).is_err());
        assert!(install(&dir.join("9"), "9", &game).is_err());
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
        assert!(install(&dir.join("2"), "2", &game).is_err());
        assert_eq!(read(game.join(PARTS[1])), "own options");
        assert!(!game.join(BEFORE).exists());
        drop(open);
        install(&dir.join("2"), "2", &game).unwrap();
        let open = lock();
        assert!(restore(&game).is_err());
        assert_eq!(installed(&game).as_deref(), Some("2"));
        drop(open);
        restore(&game).unwrap();
        assert_eq!(read(game.join("ddraw.dll")), "own");
        fs::remove_dir_all(dir).unwrap();
    }
}
