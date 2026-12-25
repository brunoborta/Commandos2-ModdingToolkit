#![windows_subsystem = "windows"]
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
        .filter(|model| dir.join(format!("{model}.png")).is_file())
        .collect())
}
#[tauri::command]
fn prediction(hash: String, model: String) -> Result<Response, String> {
    if !PREVIEWS.contains(&model.as_str()) {
        return Err("Unknown model".into());
    }
    let path = cache_dir(&hash)?.join(format!("{model}.png"));
    let bytes = std::fs::read(path).map_err(|e| e.to_string())?;
    if bytes.get(16..24) != Some(&[0, 0, 10, 0, 0, 0, 7, 128]) {
        return Err("Expected 2560 x 1920 PNG".into());
    }
    Ok(Response::new(bytes))
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(Mutex::new(Session::default()))
        .invoke_handler(tauri::generate_handler![
            load, frames, pixels, available, prediction
        ])
        .run(tauri::generate_context!())
        .expect("Viewer startup failed");
}
