use crate::{videos::VideoJob, Session, PREVIEWS};
use std::io::{BufRead, BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::Mutex;
use tauri::ipc::{Channel, InvokeBody, Request};
use tauri_plugin_dialog::DialogExt;

fn png_name(name: &str) -> String {
    let stem: String = name
        .chars()
        .filter(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_'))
        .take(96)
        .collect();
    format!("C2-{stem}.png")
}

#[tauri::command]
pub async fn save_png(
    app: tauri::AppHandle,
    request: Request<'_>,
) -> Result<Option<PathBuf>, String> {
    let InvokeBody::Raw(bytes) = request.body() else {
        return Err("Missing PNG".into());
    };
    if !bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        return Err("Invalid PNG".into());
    }
    let name = request
        .headers()
        .get("x-image-name")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("image");
    let Some(file) = app
        .dialog()
        .file()
        .add_filter("PNG image", &["png"])
        .set_file_name(png_name(name))
        .blocking_save_file()
    else {
        return Ok(None);
    };
    let path = file.into_path().map_err(|e| e.to_string())?;
    if !path
        .extension()
        .is_some_and(|s| s.eq_ignore_ascii_case("png"))
    {
        return Err("Choose a filename ending in .png".into());
    }
    std::fs::write(&path, bytes).map_err(|e| e.to_string())?;
    Ok(Some(path))
}

static WORKER: Mutex<()> = Mutex::new(());
// The process at work, for Stop.
static CHILD: Mutex<Option<u32>> = Mutex::new(None);

#[tauri::command]
pub fn stop() -> Result<(), String> {
    let child = CHILD.lock().unwrap();
    let Some(id) = *child else { return Ok(()) };
    // With the FFmpeg and Python it started.
    let mut cmd = Command::new("taskkill.exe");
    cmd.args(["/T", "/F", "/PID", &id.to_string()]);
    hide_console(&mut cmd);
    cmd.output().map(|_| ()).map_err(|e| e.to_string())
}

fn hide_console(cmd: &mut Command) {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
}

// The packaged viewer has the scripts next to it (package.ps1); otherwise, the checkout.
pub fn root() -> PathBuf {
    if let Some(dir) = std::env::current_exe()
        .ok()
        .and_then(|exe| exe.parent().map(Path::to_owned))
        .filter(|dir| dir.join("tools/viewer_job.py").is_file())
    {
        return dir;
    }
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(3)
        .unwrap()
        .to_owned()
}

// The packaged viewer brings uv, which downloads a Python of its own. All of it stays in the folder.
fn own_python(root: &Path, progress: &Channel<String>) -> Result<(), String> {
    let uv = root.join("uv.exe");
    if !uv.is_file() {
        return Ok(());
    }
    // Some files of PyTorch have long names, and Windows stops at 260 characters.
    if root.as_os_str().len() > 90 {
        return Err("Move the toolkit to a folder with a shorter path, such as C:\\C2Toolkit.".into());
    }
    let _ = progress.send("Downloading Python…".into());
    let mut cmd = Command::new(uv);
    cmd.args(["venv", "--no-config", "--no-cache", "--managed-python"])
        .args(["--python", "3.13", "--clear", "target/ai-env"])
        .env("UV_PYTHON_INSTALL_DIR", root.join("target/python"));
    run(cmd, None, progress)
}

fn run(mut cmd: Command, input: Option<Vec<u8>>, progress: &Channel<String>) -> Result<(), String> {
    hide_console(&mut cmd);
    let mut child = cmd
        .current_dir(root())
        .stdin(if input.is_some() {
            Stdio::piped()
        } else {
            Stdio::null()
        })
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("Cannot start {}. {e}", cmd.get_program().to_string_lossy()))?;
    *CHILD.lock().unwrap() = Some(child.id());
    let mut errors = child.stderr.take().unwrap();
    let reader = std::thread::spawn(move || {
        let mut bytes = Vec::new();
        let _ = errors.read_to_end(&mut bytes);
        String::from_utf8_lossy(&bytes).into_owned()
    });
    let sent = input.map(|data| child.stdin.take().unwrap().write_all(&data));
    for line in BufReader::new(child.stdout.take().unwrap())
        .lines()
        .map_while(Result::ok)
    {
        let _ = progress.send(line);
    }
    let status = {
        let mut running = CHILD.lock().unwrap();
        *running = None;
        child.wait().map_err(|e| e.to_string())?
    };
    let log = reader.join().unwrap_or_default();
    if !status.success() {
        let lines: Vec<_> = log.lines().collect();
        return Err(format!(
            "Generation failed. {}",
            lines[lines.len().saturating_sub(6)..].join("\n")
        ));
    }
    if let Some(Err(e)) = sent {
        return Err(e.to_string());
    }
    Ok(())
}

#[tauri::command]
pub async fn generate(
    app: tauri::AppHandle,
    job: String,
    game: Option<PathBuf>,
    source: Option<[usize; 3]>,
    video: Option<VideoJob>,
    setup: bool,
    progress: Channel<String>,
) -> Result<(), String> {
    use tauri::Manager;
    tauri::async_runtime::spawn_blocking(move || {
        let _guard = WORKER.try_lock().map_err(|_| "Another render is running")?;
        let root = root();
        let bin = std::env::current_exe()
            .map_err(|e| e.to_string())?
            .parent()
            .unwrap()
            .to_owned();
        let python = root.join("target/ai-env/Scripts/python.exe");
        let script = root.join("tools/viewer_job.py");
        if !script.is_file() {
            return Err(
                "Open the viewer built from the Toolkit checkout with its tools folder.".into(),
            );
        }
        let input = if PREVIEWS.contains(&job.as_str()) {
            let [generation, id, index] = source.ok_or("Choose a menu background")?;
            let state = app.state::<Mutex<Session>>();
            let mut s = state.lock().unwrap();
            let gallery = s.gallery(generation, id)?;
            let frame = gallery.frames.get(index).ok_or("Unknown frame")?;
            if (frame.width, frame.height) != (640, 480) {
                return Err("Choose a 640 × 480 layer".into());
            }
            Some(gallery.rgba(index).map_err(|e| e.to_string())?)
        } else if job == "menus" {
            let dir = game.as_ref().ok_or("Choose your game folder")?;
            if !dir.is_absolute() || !dir.join("DATA.PCK").is_file() {
                return Err("Select the Commandos 2 folder containing DATA.PCK.".into());
            }
            if !bin.join("commandos.exe").is_file() {
                return Err("Build the CLI first: cargo build --locked --bin commandos".into());
            }
            None
        } else if job == "pointer" || job == "hud" {
            let dir = game.as_ref().ok_or("Choose your game folder")?;
            if !dir.is_absolute() || !dir.join("DATA.PCK").is_file() {
                return Err("Select the Commandos 2 folder containing DATA.PCK.".into());
            }
            None
        } else {
            let file = match (job.as_str(), &video) {
                ("videos", _) => "DATARO.pop".into(),
                ("video", Some(video)) if video.known() => format!("{}.pop", video.name),
                _ => return Err("Unknown render".into()),
            };
            let dir = game.as_ref().ok_or("Choose your game folder")?;
            if !dir.is_absolute() || !dir.join("DATA/WOFIP").join(&file).is_file() {
                return Err(format!(
                    "Select the Commandos 2 folder containing DATA/WOFIP/{file}."
                ));
            }
            None
        };
        if setup {
            if !python.is_file() {
                own_python(&root, &progress)?;
            }
            let mut cmd = Command::new(if python.is_file() {
                python.clone()
            } else {
                "python.exe".into()
            });
            cmd.args(["-E", "-s", "-u", "-X", "utf8"])
                .arg(&script)
                .arg(&job)
                .arg("--setup");
            if let Some(video) = &video {
                cmd.args(["--process", &video.process]);
            }
            run(cmd, None, &progress)?;
        }
        if !python.is_file() {
            return Err(
                "Choose Install requirements to set up Python and the selected model.".into(),
            );
        }
        let mut cmd = Command::new(python);
        cmd.args(["-E", "-s", "-u", "-X", "utf8"])
            .arg(&script)
            .arg(job)
            .arg("--bin")
            .arg(bin);
        if let Some(dir) = game {
            cmd.arg("--game").arg(dir);
        }
        if let Some(video) = &video {
            cmd.args(["--video", &video.name]);
            cmd.args(["--process", &video.process]);
            cmd.args(["--mode", &video.mode]);
        }
        run(cmd, input, &progress)
    })
    .await
    .map_err(|e| e.to_string())?
}
