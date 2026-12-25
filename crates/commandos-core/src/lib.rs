//! Read-only parsers for classic Commandos 2. Format reference: CMDT, see CMDT-LICENSE.txt.
use serde::Serialize;
use std::{
    collections::HashSet,
    fs::File,
    io::{self, Read, Seek, SeekFrom},
    path::Path,
};

fn invalid() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "Invalid or unsupported Commandos data",
    )
}
fn take(b: &[u8], start: usize, len: usize) -> io::Result<&[u8]> {
    b.get(start..start.checked_add(len).ok_or_else(invalid)?)
        .ok_or_else(invalid)
}
fn num(b: &[u8], p: usize) -> io::Result<usize> {
    Ok(u32::from_le_bytes(take(b, p, 4)?.try_into().unwrap()) as usize)
}
fn name(b: &[u8]) -> String {
    encoding_rs::WINDOWS_1252
        .decode(b.split(|&v| v == 0).next().unwrap())
        .0
        .into_owned()
}

#[derive(Serialize, Clone)]
pub struct Entry {
    pub path: String,
    pub size: usize,
    #[serde(skip)]
    offset: u64,
}
pub struct Pack {
    file: File,
    pub entries: Vec<Entry>,
}
impl Pack {
    pub fn open(path: impl AsRef<Path>) -> io::Result<Self> {
        let mut file = File::open(path)?;
        let length = file.metadata()?.len();
        let mut entries = Vec::new();
        let mut pos = 0u64;
        let mut dirs = Vec::new();
        let mut prefix: String = String::new();
        let mut seen = HashSet::new();
        loop {
            if !seen.insert(pos) || seen.len() > 250000 || prefix.len() > 1024 {
                return Err(invalid());
            }
            file.seek(SeekFrom::Start(pos))?;
            let mut rec = [0; 48];
            file.read_exact(&mut rec)?;
            let kind = rec[36];
            if kind == 255 {
                prefix = dirs.pop().ok_or_else(invalid)?;
                if dirs.is_empty() {
                    break;
                }
                pos += 48;
                continue;
            }
            let label = name(&rec[..36]);
            if label.is_empty() || (pos == 0 && (kind != 1 || label != "DATA")) {
                return Err(invalid());
            }
            let path = format!("{prefix}{label}");
            let offset = num(&rec, 44)? as u64;
            let size = num(&rec, 40)?;
            match kind {
                1 => {
                    dirs.push(prefix);
                    prefix = format!("{path}/");
                    pos = offset
                }
                0 if offset + size as u64 <= length => entries.push(Entry { path, size, offset }),
                _ => return Err(invalid()),
            }
            // Subdirectories are inline; the record after their end marker resumes the parent.
            if kind == 0 {
                pos += 48
            }
        }
        Ok(Self { file, entries })
    }
    pub fn read(&mut self, id: usize) -> io::Result<Vec<u8>> {
        let e = self.entries.get(id).ok_or_else(invalid)?;
        if e.size > 64 * 1024 * 1024 || !e.path.to_ascii_lowercase().ends_with(".grl") {
            return Err(invalid());
        }
        self.file.seek(SeekFrom::Start(e.offset))?;
        let mut data = vec![0; e.size];
        self.file.read_exact(&mut data)?;
        Ok(data)
    }
}

#[derive(Serialize, Clone, Debug)]
pub struct Frame {
    pub name: String,
    pub width: usize,
    pub height: usize,
    pub palette: usize,
    pub compression: usize,
    pub x: i32,
    pub y: i32,
    #[serde(skip)]
    start: usize,
    #[serde(skip)]
    length: usize,
}
pub struct Gallery {
    pub frames: Vec<Frame>,
    data: Vec<u8>,
    palettes: Vec<usize>,
}
impl Gallery {
    pub fn parse(data: Vec<u8>) -> io::Result<Self> {
        let b = &data;
        if take(b, 0, 4)? != b"GFRL" || num(b, 4)? != 100 || num(b, 16)? != 64 || num(b, 20)? != 44
        {
            return Err(invalid());
        }
        let (n, p) = (num(b, 8)?, num(b, 12)?);
        if n > 65536 || p > 65536 {
            return Err(invalid());
        }
        let base = 24 + 64 * n + 44 * p;
        take(b, 0, base)?;
        let mut palettes = Vec::new();
        for i in 0..p {
            let offset = base + num(b, 24 + 64 * n + i * 44 + 32)?;
            take(b, offset, 768)?;
            palettes.push(offset);
        }
        let mut frames = Vec::new();
        for i in 0..n {
            let h = take(b, 24 + i * 64, 64)?;
            let length = num(h, 36)?;
            if length == 0 {
                continue;
            }
            let f = Frame {
                name: name(&h[..32]),
                start: base + num(h, 32)?,
                length,
                palette: num(h, 40)?,
                compression: num(h, 44)?,
                width: num(h, 48)?,
                height: num(h, 52)?,
                x: num(h, 56)? as i32,
                y: num(h, 60)? as i32,
            };
            if f.palette >= p
                || f.width == 0
                || f.height == 0
                || f.width > 8192
                || f.height > 8192
                || f.width * f.height > 16777216
            {
                return Err(invalid());
            }
            take(b, f.start, length)?;
            frames.push(f);
        }
        Ok(Self {
            frames,
            data,
            palettes,
        })
    }
    pub fn rgba(&self, index: usize) -> io::Result<Vec<u8>> {
        let f = self.frames.get(index).ok_or_else(invalid)?;
        let block = take(&self.data, f.start, f.length)?;
        let pal = take(&self.data, self.palettes[f.palette], 768)?;
        let rows = block.get(4 + 4 * f.height..).ok_or_else(invalid)?;
        let mut out = Vec::with_capacity(f.width * f.height * 4);
        for y in 0..f.height {
            let start = num(block, 4 + y * 4)?;
            let end = if y + 1 == f.height {
                rows.len()
            } else {
                num(block, 8 + y * 4)?
            };
            let line = rows.get(start..end).ok_or_else(invalid)?;
            let mode = match f.compression {
                2 | 4 => (4, 1),
                0x142 if y + 1 < f.height => (2, 1),
                _ => (2, 2),
            };
            decode(line, pal, f.width, mode, &mut out)?;
        }
        Ok(out)
    }
}
fn decode(
    mut line: &[u8],
    pal: &[u8],
    width: usize,
    (period, stride): (usize, usize),
    out: &mut Vec<u8>,
) -> io::Result<()> {
    let mut remaining = width;
    let mut phase = 0;
    while let Some((&count, tail)) = line.split_first() {
        line = tail;
        let n = count as usize;
        remaining = remaining.checked_sub(n).ok_or_else(invalid)?;
        if phase == 0 {
            out.resize(out.len() + 4 * n, 0)
        } else {
            for pair in take(line, 0, n * stride)?.chunks_exact(stride) {
                out.extend_from_slice(take(pal, pair[0] as usize * 3, 3)?);
                out.push(255);
            }
            line = &line[n * stride..];
        }
        phase = (phase + 1) % period;
    }
    if remaining != 0 {
        return Err(invalid());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn literal_and_transparent_runs() {
        let mut out = vec![];
        decode(
            &[1, 1, 0, 1, 1, 0, 1],
            &[7, 8, 9, 10, 11, 12],
            4,
            (4, 1),
            &mut out,
        )
        .unwrap();
        assert_eq!(out, [0, 0, 0, 0, 7, 8, 9, 255, 10, 11, 12, 255, 0, 0, 0, 0])
    }
    #[test]
    fn bad_runs() {
        for row in [&[3][..], &[1], &[0, 2, 1]] {
            assert!(decode(row, &[0; 768], 2, (4, 1), &mut vec![]).is_err())
        }
    }
    #[test]
    fn rejects_short_header() {
        assert!(Gallery::parse(b"GFRL".to_vec()).is_err())
    }
    #[test]
    fn rejects_cycle() {
        let path = std::env::temp_dir().join(format!("c2-cycle-{}.pck", std::process::id()));
        let mut b = [0; 48];
        b[..4].copy_from_slice(b"DATA");
        b[36] = 1;
        std::fs::write(&path, b).unwrap();
        assert!(Pack::open(&path).is_err());
        std::fs::remove_file(path).unwrap()
    }
}
