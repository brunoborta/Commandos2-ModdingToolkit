#![windows_subsystem = "windows"]
mod generation;
mod menus;
use commandos_core::{Entry, Frame, Gallery, Pack};
use std::{path::PathBuf, sync::Mutex};
use tauri::{ipc::Response, State};

#[derive(Default)]
struct Session {
    pack: Option<Pack>,
    selected: Option<(usize, Gallery)>,
    generation: usize,
}
type Store<'a> = State<'a, Mutex<Session>>;
#[tauri::command]
fn load(path: Option<String>, state: Store<'_>) -> Result<(usize, String, Vec<Entry>), String> {
    let path = path.map(PathBuf::from).unwrap_or_else(|| {
        PathBuf::from(
            r"C:\Program Files (x86)\Steam\steamapps\common\Commandos 2 Men of Courage\DATA.PCK",
        )
    });
    if !path
        .extension()
        .is_some_and(|e| e.eq_ignore_ascii_case("pck"))
    {
        return Err("Choose a classic .PCK file".into());
    }
    let pack = Pack::open(&path).map_err(|e| e.to_string())?;
    let mut s = state.lock().unwrap();
    s.generation += 1;
    let response = (
        s.generation,
        path.file_name().unwrap().to_string_lossy().into_owned(),
        pack.entries.clone(),
    );
    s.pack = Some(pack);
    s.selected = None;
    Ok(response)
}
impl Session {
    fn gallery(&mut self, generation: usize, id: usize) -> Result<&Gallery, String> {
        if self.generation != generation {
            return Err("Archive changed".into());
        }
        if !self.selected.as_ref().is_some_and(|v| v.0 == id) {
            let data = self
                .pack
                .as_mut()
                .ok_or("Open an archive")?
                .read(id)
                .map_err(|e| e.to_string())?;
            self.selected = Some((id, Gallery::parse(data).map_err(|e| e.to_string())?));
        }
        Ok(&self.selected.as_ref().unwrap().1)
    }
}
#[tauri::command]
fn frames(generation: usize, id: usize, state: Store<'_>) -> Result<Vec<Frame>, String> {
    Ok(state
        .lock()
        .unwrap()
        .gallery(generation, id)?
        .frames
        .clone())
}
#[tauri::command]
fn pixels(
    generation: usize,
    id: usize,
    index: usize,
    state: Store<'_>,
) -> Result<Response, String> {
    state
        .lock()
        .unwrap()
        .gallery(generation, id)?
        .rgba(index)
        .map(Response::new)
        .map_err(|e| e.to_string())
}
const PREVIEWS: [&str; 3] = ["swinir", "real", "ultra"];
// Finished 16:9 screens, as opposed to upscales of the 4:3 layer.
const REDESIGNS: [&str; 2] = ["redesign", "redesign-hover"];

fn preview_size(model: &str) -> Option<(u32, u32)> {
    if PREVIEWS.contains(&model) {
        Some((2560, 1920))
    } else if REDESIGNS.contains(&model) {
        Some((1920, 1080))
    } else {
        None
    }
}

fn png_size(bytes: &[u8]) -> Option<(u32, u32)> {
    if !bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        return None;
    }
    let word = |at: usize| Some(u32::from_be_bytes(bytes.get(at..at + 4)?.try_into().ok()?));
    Some((word(16)?, word(20)?))
}

fn cache_dir(hash: &str) -> Result<PathBuf, String> {
    if hash.len() != 64 || !hash.bytes().all(|c| c.is_ascii_hexdigit()) {
        return Err("Invalid preview id".into());
    }
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    Ok(exe.with_file_name("preview-cache").join(hash))
}
#[tauri::command]
fn available(hash: String) -> Result<Vec<&'static str>, String> {
    let dir = cache_dir(&hash)?;
    Ok(PREVIEWS
        .into_iter()
        .chain(REDESIGNS)
        .filter(|model| dir.join(format!("{model}.png")).is_file())
        .collect())
}
#[tauri::command]
fn prediction(hash: String, model: String) -> Result<Response, String> {
    let (width, height) = preview_size(&model).ok_or("Unknown model")?;
    let path = cache_dir(&hash)?.join(format!("{model}.png"));
    let bytes = std::fs::read(path).map_err(|e| e.to_string())?;
    if png_size(&bytes) != Some((width, height)) {
        return Err(format!("Expected {width} x {height} PNG"));
    }
    Ok(Response::new(bytes))
}

#[tauri::command]
fn full_movie(clip: String, app: tauri::AppHandle) -> Result<[PathBuf; 4], String> {
    use tauri::Manager;
    let method = match clip.as_str() {
        "pyro" => "anime",
        "history" => "bicubic",
        _ => return Err("Unknown clip".into()),
    };
    let dir = std::env::current_exe()
        .map_err(|e| e.to_string())?
        .with_file_name("video-cache")
        .join("full");
    let paths = [
        dir.join(format!("{clip}-original.webm")),
        dir.join(format!("{clip}-{method}.mp4")),
        dir.join(format!("{clip}-source.wav")),
        dir.join(format!("{clip}-aac.wav")),
    ];
    for path in &paths {
        if !path.is_file() {
            return Err("Choose Generate movie to create the full comparison.".into());
        }
        app.asset_protocol_scope()
            .allow_file(path)
            .map_err(|e| e.to_string())?;
    }
    Ok(paths)
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(Mutex::new(Session::default()))
        .invoke_handler(tauri::generate_handler![
            load,
            frames,
            pixels,
            available,
            prediction,
            full_movie,
            generation::generate,
            generation::save_png,
            menus::hd_menus,
            menus::hd_menu
        ])
        .run(tauri::generate_context!())
        .expect("Viewer startup failed");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn redesigns_are_widescreen_and_upscales_keep_4_3() {
        assert_eq!(preview_size("redesign"), Some((1920, 1080)));
        assert_eq!(preview_size("real"), Some((2560, 1920)));
        assert_eq!(preview_size("../real"), None);
    }

    #[test]
    fn png_size_reads_the_header_and_rejects_other_data() {
        let mut png = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR".to_vec();
        assert_eq!(png_size(&png), None);
        png.extend([0, 0, 7, 128, 0, 0, 4, 56]);
        assert_eq!(png_size(&png), Some((1920, 1080)));
        png[0] = 0;
        assert_eq!(png_size(&png), None);
    }
}
