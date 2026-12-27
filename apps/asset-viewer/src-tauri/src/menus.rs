//! The HD menus that tools/hd-menus installed for ModernPatch
use std::path::{Path, PathBuf};
use tauri::ipc::Response;

const MENUS: [&str; 58] = [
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
    "failed",
    "completed",
    "results",
    "congratulations",
    "loading",
    "loading-sb_nocturna",
    "loading-sb",
    "loading-hl",
    "loading-bu",
    "loading-kw",
    "loading-is",
    "loading-pt",
    "loading-ry",
    "loading-pa",
    "loading-cz",
    "history-sbn",
    "history-hl",
    "history-bu",
    "history-kw",
    "history-is",
    "history-pt",
    "history-ry",
    "history-pa",
    "history-cz",
    "photo-sbnocturna",
    "photo-sb",
    "photo-hl",
    "photo-bu",
    "photo-kw",
    "photo-is",
    "photo-pt",
    "photo-ry",
    "photo-pa",
    "photo-cz",
    "credits-0",
    "credits-1",
    "credits-2",
    "credits-3",
    "credits-4",
    "credits-5",
    "credits-6",
    "credits-7",
    "credits-8",
];
/// The ones after the first two are of the loading screens
const PARTS: [&str; 7] = [
    "normal.bmp",
    "hover.bmp",
    "fuse.bmp",
    "spark.bmp",
    "fill.bmp",
    "order.bmp",
    "layout.ini",
];

fn file(game: &Path, name: &str, part: &str) -> Option<PathBuf> {
    (MENUS.contains(&name) && PARTS.contains(&part))
        .then(|| game.join("Commandos2-ModernPatch/hd").join(name).join(part))
}

#[tauri::command]
pub fn hd_menus(game: PathBuf) -> Vec<&'static str> {
    MENUS
        .into_iter()
        .filter(|name| file(&game, name, "normal.bmp").is_some_and(|path| path.is_file()))
        .collect()
}

#[tauri::command]
pub fn hd_menu(game: PathBuf, name: String, part: String) -> Result<Response, String> {
    let path = file(&game, &name, &part).ok_or("Unknown menu")?;
    std::fs::read(path)
        .map(Response::new)
        .map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_known_files_are_read() {
        let game = Path::new("game");
        let path = file(game, "missions", "hover.bmp").unwrap();
        assert!(path.ends_with("Commandos2-ModernPatch/hd/missions/hover.bmp"));
        assert_eq!(file(game, "../missions", "hover.bmp"), None);
        assert_eq!(file(game, "missions", "../hover.bmp"), None);
    }
}
