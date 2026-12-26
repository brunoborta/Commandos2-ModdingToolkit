//! The HD menus that tools/hd-menus installed for ModernPatch
use std::path::{Path, PathBuf};
use tauri::ipc::Response;

const MENUS: [&str; 15] = [
    "main",
    "options",
    "sound",
    "game",
    "controls",
    "players",
    "missions",
    "load",
    "medals",
    "ingame",
    "ingame-options",
    "ingame-game",
    "save",
    "confirm",
    "notice",
];

fn picture(game: &Path, name: &str, hot: bool) -> Option<PathBuf> {
    let file = if hot { "hover.bmp" } else { "normal.bmp" };
    MENUS
        .contains(&name)
        .then(|| game.join("Commandos2-ModernPatch/hd").join(name).join(file))
}

#[tauri::command]
pub fn hd_menus(game: PathBuf) -> Vec<&'static str> {
    MENUS
        .into_iter()
        .filter(|name| picture(&game, name, false).is_some_and(|path| path.is_file()))
        .collect()
}

#[tauri::command]
pub fn hd_menu(game: PathBuf, name: String, hot: bool) -> Result<Response, String> {
    let path = picture(&game, &name, hot).ok_or("Unknown menu")?;
    std::fs::read(path)
        .map(Response::new)
        .map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_known_menus_have_a_picture() {
        let game = Path::new("game");
        let path = picture(game, "missions", true).unwrap();
        assert!(path.ends_with("Commandos2-ModernPatch/hd/missions/hover.bmp"));
        assert_eq!(picture(game, "../missions", false), None);
    }
}
