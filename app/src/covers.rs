//! Loadout pictures: a little block texture made from each loadout's id, or a picture you chose.
use crate::config::{cfg, data_dir, text};
use crate::files::write_atomic;
use crate::{err, re, Res};
use base64::Engine;
use rand::Rng;
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::path::PathBuf;

type Rgb = [i64; 3];
const MATERIALS: [[Rgb; 4]; 10] = [ // base, dark, light, ore
    [[86, 125, 70], [60, 92, 50], [118, 160, 92], [196, 176, 96]],
    [[176, 104, 74], [132, 74, 52], [212, 140, 102], [92, 168, 142]],
    [[122, 92, 172], [92, 66, 136], [164, 132, 212], [232, 196, 248]],
    [[80, 150, 150], [56, 112, 116], [116, 190, 182], [220, 240, 228]],
    [[92, 96, 108], [64, 68, 78], [124, 128, 140], [232, 92, 72]],
    [[198, 178, 128], [164, 142, 96], [226, 208, 160], [110, 86, 60]],
    [[56, 84, 160], [40, 60, 122], [88, 118, 196], [236, 204, 92]],
    [[148, 64, 60], [110, 44, 44], [184, 92, 80], [244, 196, 120]],
    [[214, 182, 72], [176, 144, 48], [240, 214, 110], [255, 248, 196]],
    [[70, 118, 108], [50, 88, 82], [98, 150, 136], [180, 220, 120]],
];
const PATTERNS: [&str; 6] = ["ore", "bricks", "planks", "checks", "stripes", "smooth"];
const EMBLEMS: [(&str, [&str; 8]); 10] = [
    ("sword", ["......##", ".....###", "....###.", ".#.###..", "..###...", "..##....", ".#..#...", "#......."]),
    ("pickaxe", [".#####..", "##...##.", ".....##.", "....##.#", "...##...", "..##....", ".##.....", "##......"]),
    ("heart", ["........", ".##..##.", "########", "########", ".######.", "..####..", "...##...", "........"]),
    ("star", ["...##...", "...##...", "########", ".######.", "..####..", ".##..##.", ".#....#.", "........"]),
    ("gem", ["........", "..####..", ".######.", "########", ".######.", "..####..", "...##...", "........"]),
    ("flame", ["...#....", "...##...", "..###.#.", ".#####..", ".######.", "########", ".######.", "..####.."]),
    ("leaf", [".....###", "...#####", "..######", ".######.", ".#####..", ".####...", ".#......", "#......."]),
    ("shield", ["########", "########", "########", "########", ".######.", ".######.", "..####..", "...##..."]),
    ("house", ["...##...", "..####..", ".######.", "########", ".##..##.", ".##..##.", ".##..##.", ".######."]),
    ("potion", ["...##...", "...##...", "..####..", ".######.", "########", "########", "########", ".######."]),
];
const LETTERS: &str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
const FONT: [&str; 36] = [ // 5x7
    "01110 10001 10001 11111 10001 10001 10001", "11110 10001 10001 11110 10001 10001 11110", "01111 10000 10000 10000 10000 10000 01111",
    "11110 10001 10001 10001 10001 10001 11110", "11111 10000 10000 11110 10000 10000 11111", "11111 10000 10000 11110 10000 10000 10000",
    "01111 10000 10000 10011 10001 10001 01111", "10001 10001 10001 11111 10001 10001 10001", "11111 00100 00100 00100 00100 00100 11111",
    "00111 00010 00010 00010 00010 10010 01100", "10001 10010 10100 11000 10100 10010 10001", "10000 10000 10000 10000 10000 10000 11111",
    "10001 11011 10101 10101 10001 10001 10001", "10001 11001 10101 10011 10001 10001 10001", "01110 10001 10001 10001 10001 10001 01110",
    "11110 10001 10001 11110 10000 10000 10000", "01110 10001 10001 10001 10101 10010 01101", "11110 10001 10001 11110 10100 10010 10001",
    "01111 10000 10000 01110 00001 00001 11110", "11111 00100 00100 00100 00100 00100 00100", "10001 10001 10001 10001 10001 10001 01110",
    "10001 10001 10001 10001 10001 01010 00100", "10001 10001 10001 10101 10101 10101 01010", "10001 10001 01010 00100 01010 10001 10001",
    "10001 10001 01010 00100 00100 00100 00100", "11111 00001 00010 00100 01000 10000 11111", "01110 10001 10011 10101 11001 10001 01110",
    "00100 01100 00100 00100 00100 00100 01110", "01110 10001 00001 00010 00100 01000 11111", "11110 00001 00001 01110 00001 00001 11110",
    "00010 00110 01010 10010 11111 00010 00010", "11111 10000 11110 00001 00001 10001 01110", "00110 01000 10000 11110 10001 10001 01110",
    "11111 00001 00010 00100 01000 01000 01000", "01110 10001 10001 01110 10001 10001 01110", "01110 10001 10001 01111 00001 00010 01100",
];

/// The pixels of a cover, 16 by 16.
pub fn pixels(seed: &str, cv: &Value, name: &str) -> [[Rgb; 16]; 16] {
    let h = Sha256::digest(seed.as_bytes());
    // the last 64 bits of the hash are all the generator ever uses
    let mut rnd = u64::from_be_bytes(h[24..32].try_into().unwrap());
    let mut nxt = |n: i64| {
        rnd = rnd.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((rnd >> 33) as i64) % n
    };
    let [base, dark, light, ore] = match cv["hex"].as_str().filter(|h| re!(r"^#[0-9a-fA-F]{6}$").is_match(h)) {
        Some(hx) => {
            let b: Rgb = std::array::from_fn(|i| i64::from_str_radix(&hx[1 + i * 2..3 + i * 2], 16).unwrap());
            [b, b.map(|v| (v as f64 * 0.72) as i64), b.map(|v| ((v as f64 * 1.22 + 14.0) as i64).min(255)), b.map(|v| (255 - v / 2 + 30).min(255))]
        }
        None => MATERIALS[cv["mat"].as_u64().map(|m| m as usize).filter(|m| *m < 10).unwrap_or(h[0] as usize % 10)],
    };
    let pattern = cv["pattern"].as_str().filter(|p| PATTERNS.contains(p)).unwrap_or("ore");
    let mut px = [[base; 16]; 16];
    let seams: Vec<i64> = (0..4).map(|_| nxt(16)).collect();
    for y in 0..16i64 {
        for x in 0..16i64 {
            let r = nxt(10);
            let c = match pattern {
                "bricks" => {
                    let off = if (y / 4) % 2 == 1 { 4 } else { 0 };
                    if y % 4 == 3 || (x + off) % 8 == 7 { dark } else if r > 8 { light } else { base }
                }
                "planks" => if y % 4 == 3 || x == seams[(y / 4) as usize] { dark } else if (x * 7 + y / 4 * 3) % 11 == 0 || r > 8 { light } else { base },
                "checks" => if r == 0 { dark } else if (x / 4 + y / 4) % 2 == 1 { base } else { light },
                "stripes" => if r == 0 { dark } else if ((x + y) / 3) % 2 == 1 { light } else { base },
                "smooth" => { let t = y as f64 / 15.0; std::array::from_fn(|i| (light[i] as f64 * (1.0 - t) + dark[i] as f64 * t) as i64) }
                _ => if r < 3 { dark } else if r > 7 { light } else { base },
            };
            let j = if pattern == "smooth" { 3 } else { 6 };
            let d = nxt(2 * j + 1) - j;
            px[y as usize][x as usize] = c.map(|v| (v + d).clamp(0, 255));
        }
    }
    if pattern == "ore" {
        for _ in 0..2 + h[1] % 3 {
            let (cx, cy) = (nxt(13) + 1, nxt(13) + 1);
            for (dx, dy) in [(0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1)] {
                if nxt(3) != 0 {
                    px[((cy + dy) % 16) as usize][((cx + dx) % 16) as usize] = ore;
                }
            }
        }
    }
    let on: Vec<(i64, i64)> = match cv["emblem"].as_str() {
        Some("letter") => {
            let l = cv["letter"].as_str().map(|s| s.to_uppercase()).filter(|s| !s.is_empty() && LETTERS.contains(s.as_str())).or_else(|| name.to_uppercase().chars().find(|c| LETTERS.contains(*c)).map(String::from));
            l.map(|l| FONT[LETTERS.find(&l).unwrap()].split(' ').enumerate().flat_map(|(y, r)| r.chars().enumerate().filter(|c| c.1 == '1').map(move |(x, _)| (x as i64 + 5, y as i64 + 4)).collect::<Vec<_>>()).collect()).unwrap_or_default()
        }
        Some(e) => EMBLEMS.iter().find(|x| x.0 == e).map(|x| x.1.iter().enumerate().flat_map(|(y, r)| r.chars().enumerate().filter(|c| c.1 == '#').map(move |(x, _)| (x as i64 + 4, y as i64 + 4)).collect::<Vec<_>>()).collect()).unwrap_or_default(),
        None => vec![],
    };
    for &(x, y) in &on {
        for (dx, dy) in (-1..2).flat_map(|a| (-1..2).map(move |b| (a, b))) {
            let q = (x + dx, y + dy);
            if !on.contains(&q) && (0..16).contains(&q.0) && (0..16).contains(&q.1) {
                px[q.1 as usize][q.0 as usize] = dark.map(|v| (v as f64 * 0.3) as i64);
            }
        }
    }
    for &(x, y) in &on {
        px[y as usize][x as usize] = if (x + y) % 5 != 0 { [246, 242, 232] } else { [226, 220, 206] };
    }
    px
}

pub fn png(w: u32, h: u32, rgba: bool, data: &[u8]) -> Vec<u8> {
    let mut out = vec![];
    let mut e = png::Encoder::new(&mut out, w, h);
    e.set_color(if rgba { png::ColorType::Rgba } else { png::ColorType::Rgb });
    e.set_depth(png::BitDepth::Eight);
    e.write_header().unwrap().write_image_data(data).unwrap();
    out
}

fn draw(seed: &str, cv: &Value, name: &str) -> Vec<u8> {
    let px = pixels(seed, cv, name);
    let data: Vec<u8> = (0..64 * 64).flat_map(|i| px[i / 64 / 4][i % 64 / 4].map(|v| v as u8)).collect();
    png(64, 64, false, &data)
}

fn from_settings(lid: &str, cv: &Value, name: &str) -> Vec<u8> {
    draw(cv["seed"].as_str().filter(|s| !s.is_empty()).unwrap_or(lid), cv, name)
}

fn file(lid: &str) -> PathBuf {
    data_dir().join("covers").join(format!("{lid}.png"))
}

pub fn cover(lid: &str) -> Vec<u8> {
    let (cv, name) = { let c = cfg(); let lo = &c.0["loadouts"][lid]; (lo["cover"].clone(), text(&lo["name"])) };
    if cv["custom"] == true {
        if let Ok(b) = std::fs::read(file(lid)) {
            return b;
        }
    }
    from_settings(lid, &cv, &name)
}

/// Only settings ModHub understands.
pub fn clean(o: &Value) -> Map<String, Value> {
    let mut out = Map::new();
    if let Some(m) = o["mat"].as_u64().filter(|m| *m < 10) {
        out.insert("mat".into(), json!(m));
    }
    let mut put = |k: &str, ok: bool, v: String| if ok { out.insert(k.into(), json!(v)); };
    let s = |k: &str| o[k].as_str().unwrap_or("").to_string();
    put("hex", re!(r"^#[0-9a-fA-F]{6}$").is_match(&s("hex")), s("hex").to_lowercase());
    put("pattern", PATTERNS.contains(&s("pattern").as_str()), s("pattern"));
    put("emblem", ["none", "letter"].contains(&s("emblem").as_str()) || EMBLEMS.iter().any(|e| e.0 == s("emblem")), s("emblem"));
    put("letter", s("letter").chars().count() == 1 && LETTERS.contains(&s("letter").to_uppercase()), s("letter").to_uppercase());
    put("seed", re!(r"^[A-Za-z0-9_-]{1,40}$").is_match(&s("seed")), s("seed"));
    out
}

pub fn preview(mut q: Value) -> Vec<u8> {
    if let Some(m) = q["mat"].as_str().and_then(|m| m.parse::<u64>().ok()) {
        q["mat"] = json!(m);
    }
    let opts = clean(&q);
    let lid = q["id"].as_str().filter(|i| re!(r"^[A-Za-z0-9_-]{1,64}$").is_match(i)).unwrap_or("preview").to_string();
    let (mut cv, name) = { let c = cfg(); let lo = &c.0["loadouts"][&lid]; (lo["cover"].as_object().cloned().unwrap_or_default(), text(&lo["name"])) };
    cv.remove("custom");
    if opts.contains_key("hex") {
        cv.remove("mat");
    }
    if opts.contains_key("mat") {
        cv.remove("hex");
    }
    cv.extend(opts);
    from_settings(&lid, &Value::Object(cv), &name)
}

pub fn set(lid: &str, b: &Value) -> Res<()> {
    let mut cv = { let c = cfg(); let Some(lo) = c.loadouts().get(lid) else { return err("That modpack doesn't exist.") }; lo["cover"].as_object().cloned().unwrap_or_default() };
    cv.remove("custom");
    cv.remove("v");
    match b["action"].as_str().unwrap_or("") {
        "shuffle" => { cv.insert("seed".into(), json!(format!("{:08x}", rand::thread_rng().gen::<u32>()))); }
        "material" => {
            let Some(m) = b["mat"].as_u64().filter(|m| *m < 10) else { return err("Pick one of the colours.") };
            cv.insert("mat".into(), json!(m));
            cv.shift_remove("hex");
        }
        "set" => {
            let new = clean(&b["opts"]);
            if new.contains_key("hex") {
                cv.shift_remove("mat");
            }
            if new.contains_key("mat") {
                cv.shift_remove("hex");
            }
            cv.extend(new);
        }
        "image" => {
            let Ok(raw) = base64::engine::general_purpose::STANDARD.decode(text(&b["data"])) else { return err("Couldn't read that picture.") };
            if raw.len() > 400_000 || raw.len() < 24 || &raw[..8] != b"\x89PNG\r\n\x1a\n" || &raw[12..16] != b"IHDR" {
                return err("That picture is too big or isn't a PNG.");
            }
            let n = |i: usize| u32::from_be_bytes(raw[i..i + 4].try_into().unwrap());
            if !(8..=512).contains(&n(16)) || !(8..=512).contains(&n(20)) {
                return err("Use a picture between 8 and 512 pixels across.");
            }
            write_atomic(&file(lid), &raw, false)?;
            cv = json!({"custom": true, "v": format!("{:06x}", rand::thread_rng().gen::<u32>() & 0xffffff)}).as_object().unwrap().clone();
        }
        "reset" => {
            cv.clear();
            let _ = std::fs::remove_file(file(lid));
        }
        _ => return err("Unknown picture change."),
    }
    let mut c = cfg();
    if let Some(lo) = c.loadouts_mut().get_mut(lid).and_then(Value::as_object_mut) {
        if cv.is_empty() { lo.shift_remove("cover"); } else { lo.insert("cover".into(), Value::Object(cv)); }
    }
    c.save()
}

/// ModHub's mark: a 2x2 block of rounded squares on a black tile.
pub fn icon_rgba(n: u32) -> Vec<u8> {
    let nf = n as f64;
    let (pad, gap) = (nf * 0.2, nf * 0.06);
    let cell = (nf - 2.0 * pad - gap) / 2.0;
    let inside = |x: f64, y: f64, x0: f64, y0: f64, s: f64, r: f64| {
        if x < x0 || x >= x0 + s || y < y0 || y >= y0 + s {
            return false;
        }
        let (cx, cy) = (x.max(x0 + r).min(x0 + s - r), y.max(y0 + r).min(y0 + s - r));
        (x - cx).powi(2) + (y - cy).powi(2) <= r * r
    };
    let colors = [[215, 38, 61], [58, 58, 66], [58, 58, 66], [232, 230, 227]];
    (0..n * n).flat_map(|i| {
        let (x, y) = ((i % n) as f64 + 0.5, (i / n) as f64 + 0.5);
        if !inside(x, y, 0.0, 0.0, nf, nf * 0.2) {
            return [0, 0, 0, 0];
        }
        let c = (0..4).find(|k| inside(x, y, pad + (k % 2) as f64 * (cell + gap), pad + (k / 2) as f64 * (cell + gap), cell, cell * 0.2)).map(|k| colors[k]).unwrap_or([16, 16, 19]);
        [c[0], c[1], c[2], 255]
    }).collect()
}

/// The icon files shortcuts use.
pub fn icon_file() -> PathBuf {
    let p = data_dir().join("icons").join("modhub.png");
    if !p.exists() {
        let _ = write_atomic(&p, &png(256, 256, true, &icon_rgba(256)), false);
    }
    p
}
