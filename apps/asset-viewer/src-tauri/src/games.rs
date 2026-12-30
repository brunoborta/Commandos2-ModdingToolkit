//! Finds the installed copies of Commandos 2: in every Steam library, and those of GOG.
use serde::Serialize;
use std::fs;
use std::path::{Path, PathBuf};
use winreg::enums::{HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE};
use winreg::RegKey;

const STEAM: &str = r"C:\Program Files (x86)\Steam";
/// Where the GOG installers and GOG Galaxy put the games if the player does not choose.
const GOG: [&str; 2] = [r"C:\GOG Games", r"C:\Program Files (x86)\GOG Galaxy\Games"];

#[derive(Serialize, Debug, PartialEq)]
pub struct Game {
    name: &'static str,
    path: PathBuf,
}

fn is_game(folder: &Path) -> bool {
    folder.join("Comm2.exe").is_file() && folder.join("DATA.PCK").is_file()
}

fn folders_in(folder: &Path) -> Vec<PathBuf> {
    let entries = fs::read_dir(folder).into_iter().flatten().flatten();
    entries.map(|e| e.path()).filter(|p| p.is_dir()).collect()
}

/// The folders in Steam's list of libraries, whose lines are: "path"  "D:\\SteamLibrary"
fn libraries(list: &str) -> Vec<PathBuf> {
    list.lines()
        .filter_map(|line| line.trim().strip_prefix("\"path\""))
        .map(|value| value.trim().trim_matches('"').replace(r"\\", r"\").into())
        .collect()
}

fn find(steam: &Path, gog: Vec<PathBuf>) -> Vec<Game> {
    let mut found: Vec<Game> = Vec::new();
    let mut add = |name, path: PathBuf| {
        let same = |g: &Game| g.path.as_os_str().eq_ignore_ascii_case(&path);
        if is_game(&path) && !found.iter().any(same) {
            found.push(Game { name, path });
        }
    };
    let list = fs::read_to_string(steam.join(r"steamapps\libraryfolders.vdf")).unwrap_or_default();
    // The list has the names as they are written on the disk; the registry has them in lower case.
    for library in [libraries(&list), vec![steam.to_owned()]].concat() {
        let game = library.join(r"steamapps\common\Commandos 2 Men of Courage");
        let legacy = game.join("Legacy");
        add("Steam", game);
        add("Steam, Legacy Version", legacy);
    }
    for folder in gog {
        // A bundle can have the game in a folder of its own.
        let inside = folders_in(&folder);
        add("GOG", folder);
        for folder in inside {
            add("GOG", folder);
        }
    }
    found
}

/// What the installers of GOG write in the registry: a key for each game, with its folder
fn gog_folders() -> Vec<PathBuf> {
    let Ok(games) =
        RegKey::predef(HKEY_LOCAL_MACHINE).open_subkey(r"SOFTWARE\WOW6432Node\GOG.com\Games")
    else {
        return Vec::new();
    };
    games
        .enum_keys()
        .flatten()
        .filter_map(|id| {
            games
                .open_subkey(id)
                .ok()?
                .get_value::<String, _>("path")
                .ok()
        })
        .map(PathBuf::from)
        .collect()
}

#[tauri::command]
pub async fn games() -> Vec<Game> {
    let steam = RegKey::predef(HKEY_CURRENT_USER)
        .open_subkey(r"Software\Valve\Steam")
        .and_then(|key| key.get_value::<String, _>("SteamPath"))
        .map_or(STEAM.into(), |path| PathBuf::from(path.replace('/', r"\")));
    let mut gog = gog_folders();
    gog.extend(GOG.iter().flat_map(|folder| folders_in(Path::new(folder))));
    find(&steam, gog)
}

/// If a folder that the player chose still has the game
#[tauri::command]
pub async fn has_game(path: PathBuf) -> bool {
    path.is_absolute() && path.join("DATA.PCK").is_file()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn finds_the_game_in_other_libraries_and_in_gog() {
        let dir = std::env::temp_dir().join(format!("c2-games-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let game = |path: &str| {
            let folder = dir.join(path);
            fs::create_dir_all(&folder).unwrap();
            fs::write(folder.join("comm2.exe"), "").unwrap();
            fs::write(folder.join("DATA.PCK"), "").unwrap();
            folder
        };
        let steam = dir.join("Steam");
        let common = r"steamapps\common\Commandos 2 Men of Courage";
        let other = game(&format!(r"Library\{common}"));
        let legacy = game(&format!(r"Library\{common}\Legacy"));
        let gog = game(r"GOG Games\Commandos 2");
        let bundle = game(r"GOG Games\Commandos 2+3\Commandos 2");
        fs::create_dir_all(dir.join(r"GOG Games\Another game")).unwrap();
        fs::create_dir_all(steam.join("steamapps")).unwrap();
        let list = |p: &Path| p.display().to_string().replace('\\', r"\\");
        fs::write(
            steam.join(r"steamapps\libraryfolders.vdf"),
            format!(
                "\"libraryfolders\"\n{{\n\t\"0\"\n\t{{\n\t\t\"path\"\t\t\"{}\"\n\t}}\n\t\"1\"\n\t{{\n\t\t\"path\"\t\t\"{}\"\n\t\t\"label\"\t\t\"\"\n\t}}\n}}\n",
                list(&steam),
                list(&dir.join("Library"))
            ),
        )
        .unwrap();

        let upper = PathBuf::from(gog.display().to_string().to_uppercase());
        let folders = [folders_in(&dir.join("GOG Games")), vec![upper]].concat();
        let mut found = find(&steam, folders);
        assert_eq!(
            found[0],
            Game {
                name: "Steam",
                path: other
            }
        );
        assert_eq!(
            found[1],
            Game {
                name: "Steam, Legacy Version",
                path: legacy
            }
        );
        let mut in_gog: Vec<_> = found.drain(2..).map(|g| (g.name, g.path)).collect();
        in_gog.sort();
        assert_eq!(in_gog, [("GOG", gog), ("GOG", bundle)]);

        assert_eq!(find(&dir.join("nothing"), Vec::new()), []);
        fs::remove_dir_all(dir).unwrap();
    }
}
