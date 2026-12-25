use commandos_core::{Gallery, Pack};
use std::io::{self, Write};
fn main() -> io::Result<()> {
    let mut args = std::env::args().skip(1);
    let usage = "commandos <list|inspect|verify|rgba> DATA.PCK [filter|path] [frame]";
    let action = args.next().expect(usage);
    let mut pack = Pack::open(args.next().expect(usage))?;
    let filter = args.next().unwrap_or_default().to_ascii_lowercase();
    let mut count = 0;
    let mut images = 0;
    let mut pixels = 0;
    for id in 0..pack.entries.len() {
        let path = pack.entries[id].path.clone();
        let key = path.to_ascii_lowercase();
        if !key.contains(&filter) {
            continue;
        }
        if action == "list" {
            println!("{}\t{}", path, pack.entries[id].size);
            continue;
        }
        if !key.ends_with(".grl") {
            continue;
        }
        if action == "rgba" && key != filter {
            continue;
        }
        let g =
            Gallery::parse(pack.read(id)?).map_err(|e| io::Error::other(format!("{path}: {e}")))?;
        count += 1;
        if action == "rgba" {
            let idx = args.next().unwrap_or_default().parse().expect(usage);
            return io::stdout().write_all(&g.rgba(idx)?);
        }
        for (i, f) in g.frames.iter().enumerate() {
            if action == "inspect" {
                println!("{path}\t{i}\t{}\t{}x{}", f.name, f.width, f.height)
            } else if action == "verify" {
                pixels += g
                    .rgba(i)
                    .map_err(|e| io::Error::other(format!("{path} {i}: {e}")))?
                    .len()
                    / 4
            } else {
                return Err(io::Error::other(usage));
            }
            images += 1;
        }
    }
    if action != "list" {
        if count == 0 {
            return Err(io::Error::other("No matching GRLs"));
        }
        eprintln!("{count} galleries, {images} frames, {pixels} decoded pixels")
    }
    Ok(())
}
