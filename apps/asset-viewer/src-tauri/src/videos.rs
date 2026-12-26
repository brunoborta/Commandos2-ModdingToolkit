//! The videos that tools/hd-menus/videos.py rendered, in the viewer's cache and in the game
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};
use tauri::ipc::Response;

const PROCESSES: [&str; 4] = ["bicubic", "anime", "general", "real"];

#[derive(Deserialize)]
pub struct VideoJob {
    pub name: String,
    pub process: String,
    pub mode: String,
}

impl VideoJob {
    pub fn known(&self) -> bool {
        is_name(&self.name)
            && PROCESSES.contains(&self.process.as_str())
            && ["sample", "whole", "install"].contains(&self.mode.as_str())
    }
}

// Names become part of paths.
fn is_name(name: &str) -> bool {
    name.starts_with("DATA") && name.len() <= 8 && name.bytes().all(|c| c.is_ascii_alphanumeric())
}

fn cache(name: &str, sample: bool) -> Result<PathBuf, String> {
    if !is_name(name) {
        return Err("Unknown video".into());
    }
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let folder = format!("{name}{}", if sample { "-sample" } else { "" });
    Ok(exe.with_file_name("video-cache").join(folder))
}

fn rendered(dir: &Path) -> Vec<&'static str> {
    PROCESSES
        .into_iter()
        .filter(|p| dir.join(format!("{p}.mp4")).is_file())
        .collect()
}

#[derive(Serialize)]
pub struct Videos {
    sample: Vec<&'static str>,
    whole: Vec<&'static str>,
    installed: Vec<String>,
    /// processes.json: how each installed one was made
    made: String,
}

#[tauri::command]
pub fn videos(game: PathBuf, name: String) -> Result<Videos, String> {
    let dir = game.join("Commandos2-ModernPatch/hd/videos");
    let installed = std::fs::read_dir(&dir)
        .into_iter()
        .flatten()
        .flatten()
        .filter_map(|file| {
            let name = file.file_name().to_string_lossy().to_uppercase();
            name.strip_suffix(".POP").map(str::to_owned)
        })
        .collect();
    Ok(Videos {
        sample: rendered(&cache(&name, true)?),
        whole: rendered(&cache(&name, false)?),
        installed,
        made: std::fs::read_to_string(dir.join("processes.json")).unwrap_or("{}".into()),
    })
}

/// The last frame of the render under way, half original and half new
#[tauri::command]
pub fn live_frame() -> Result<Response, String> {
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    std::fs::read(exe.with_file_name("video-cache").join("live.bmp"))
        .map(Response::new)
        .map_err(|e| e.to_string())
}

/// The original, the render and the sound
#[tauri::command]
pub fn video_files(
    name: String,
    sample: bool,
    process: String,
    app: tauri::AppHandle,
) -> Result<[PathBuf; 3], String> {
    use tauri::Manager;
    if !PROCESSES.contains(&process.as_str()) {
        return Err("Unknown process".into());
    }
    let dir = cache(&name, sample)?;
    let paths = [
        dir.join("original.mp4"),
        dir.join(format!("{process}.mp4")),
        dir.join("sound.wav"),
    ];
    for path in &paths {
        app.asset_protocol_scope()
            .allow_file(path)
            .map_err(|e| e.to_string())?;
    }
    Ok(paths)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_known_jobs_run() {
        let job = |name: &str, process: &str, mode: &str| VideoJob {
            name: name.into(),
            process: process.into(),
            mode: mode.into(),
        };
        assert!(job("DATALKLL", "general", "whole").known());
        assert!(!job("DATA/../X", "general", "whole").known());
        assert!(!job("DATARO", "--help", "whole").known());
        assert!(!job("DATARO", "anime", "delete").known());
    }
}
