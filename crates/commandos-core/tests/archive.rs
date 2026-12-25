use commandos_core::{Gallery, Pack};
use std::fs;
fn put(b: &mut [u8], at: usize, n: u32) {
    b[at..at + 4].copy_from_slice(&n.to_le_bytes())
}

#[test]
fn nested_archive_with_transparent_pixel() {
    let mut grl = vec![0; 132 + 11 + 768];
    grl[..4].copy_from_slice(b"GFRL");
    for (pos, value) in [
        (4, 100),
        (8, 1),
        (12, 1),
        (16, 64),
        (20, 44),
        (60, 11),
        (68, 2),
        (72, 2),
        (76, 1),
        (120, 11),
    ] {
        put(&mut grl, pos, value);
    }
    grl[24..28].copy_from_slice(b"Test");
    grl[140..143].copy_from_slice(&[1, 1, 0]);
    grl[143..146].copy_from_slice(&[45, 67, 89]);
    let mut b = vec![0; 48 * 6];
    for (i, key, kind, address) in [
        (0, "DATA", 1, 48),
        (1, "MENUS", 1, 96),
        (2, "TEST.GRL", 0, 288),
        (3, "", 255, 0),
        (4, "TAIL", 0, 288),
        (5, "", 255, 0),
    ] {
        let p = i * 48;
        b[p..p + key.len()].copy_from_slice(key.as_bytes());
        b[p + 36] = kind;
        put(&mut b, p + 44, address);
    }
    put(&mut b, 136, grl.len() as u32);
    b.extend(grl);
    let path = std::env::temp_dir().join(format!("cmdt-nested-{}.pck", std::process::id()));
    fs::write(&path, b).unwrap();
    let mut p = Pack::open(&path).unwrap();
    assert_eq!(p.entries[0].path, "DATA/MENUS/TEST.GRL");
    assert_eq!(p.entries[1].path, "DATA/TAIL");
    let gallery = Gallery::parse(p.read(0).unwrap()).unwrap();
    assert_eq!(gallery.rgba(0).unwrap(), [0, 0, 0, 0, 45, 67, 89, 255]);
    assert!(gallery.rgba(1).is_err());
    drop(p);
    fs::remove_file(path).unwrap()
}
