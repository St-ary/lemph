//! Persistent browser state, settings, history, and URL handling.

use serde::{Deserialize, Serialize};
use std::env;
use std::fs;
use std::net::Ipv4Addr;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};
use url::Url;

pub const APP_NAME: &str = "Lemph Browser";
pub const APP_VERSION: &str = env!("CARGO_PKG_VERSION");
pub const DEFAULT_SEARCH_URL: &str = "https://lemph.stary.lol/search?q={query}";
pub const LEMPH_HOME_URL: &str = "https://lemph.stary.lol/";
pub const NEWTAB_FRIENDLY: &str = "lemph://newtab";
pub const SETTINGS_FRIENDLY: &str = "lemph://settings";
pub const HISTORY_FRIENDLY: &str = "lemph://history";
pub const BOOKMARKS_FRIENDLY: &str = "lemph://bookmarks";
pub const DOWNLOADS_FRIENDLY: &str = "lemph://downloads";
pub const EXTENSIONS_FRIENDLY: &str = "lemph://extensions";
pub const PASSWORDS_FRIENDLY: &str = "lemph://passwords";
pub const NEWTAB_ACTUAL: &str = "lemph://localhost/start.html";
pub const SETTINGS_ACTUAL: &str = "lemph://localhost/settings.html";
pub const HISTORY_ACTUAL: &str = "lemph://localhost/history.html";
pub const BOOKMARKS_ACTUAL: &str = "lemph://localhost/bookmarks.html";
pub const DOWNLOADS_ACTUAL: &str = "lemph://localhost/downloads.html";
pub const EXTENSIONS_ACTUAL: &str = "lemph://localhost/extensions.html";
pub const PASSWORDS_ACTUAL: &str = "lemph://localhost/passwords.html";
pub const MAX_HISTORY: usize = 300;
pub const MAX_BOOKMARKS: usize = 200;
pub const MAX_DOWNLOADS: usize = 100;
const MAX_EXTENSION_FILE_BYTES: u64 = 512 * 1024;
const MAX_EXTENSION_TOTAL_BYTES: usize = 1024 * 1024;

pub fn now_unix() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

fn portable_base(exe_path: &Path) -> Option<PathBuf> {
    let dir = exe_path.parent()?;
    if dir.join("portable.txt").is_file() {
        Some(dir.to_path_buf())
    } else {
        None
    }
}

fn portable_base_from_current_exe() -> Option<PathBuf> {
    env::current_exe()
        .ok()
        .and_then(|path| portable_base(&path))
}

pub fn config_dir() -> PathBuf {
    if let Ok(value) = env::var("LEMPH_BROWSER_CONFIG_DIR") {
        if !value.trim().is_empty() {
            return PathBuf::from(value);
        }
    }
    if let Some(base) = portable_base_from_current_exe() {
        return base.join("config");
    }
    #[cfg(target_os = "windows")]
    {
        if let Ok(appdata) = env::var("APPDATA") {
            return PathBuf::from(appdata).join("LemphBrowser");
        }
    }
    #[cfg(target_os = "macos")]
    {
        if let Ok(home) = env::var("HOME") {
            return PathBuf::from(home)
                .join("Library")
                .join("Application Support")
                .join("LemphBrowser");
        }
    }
    if let Ok(xdg) = env::var("XDG_CONFIG_HOME") {
        if !xdg.trim().is_empty() {
            return PathBuf::from(xdg).join("lemph-browser");
        }
    }
    if let Ok(home) = env::var("HOME") {
        if !home.trim().is_empty() {
            return PathBuf::from(home).join(".config").join("lemph-browser");
        }
    }
    PathBuf::from(".lemph-browser")
}

pub fn data_dir() -> PathBuf {
    if let Ok(value) = env::var("LEMPH_BROWSER_DATA_DIR") {
        if !value.trim().is_empty() {
            return PathBuf::from(value);
        }
    }
    if let Some(base) = portable_base_from_current_exe() {
        return base.join("data");
    }
    #[cfg(target_os = "windows")]
    {
        if let Ok(local) = env::var("LOCALAPPDATA") {
            return PathBuf::from(local).join("LemphBrowser");
        }
    }
    #[cfg(target_os = "macos")]
    {
        if let Ok(home) = env::var("HOME") {
            return PathBuf::from(home)
                .join("Library")
                .join("Application Support")
                .join("LemphBrowser");
        }
    }
    if let Ok(xdg) = env::var("XDG_DATA_HOME") {
        if !xdg.trim().is_empty() {
            return PathBuf::from(xdg).join("lemph-browser");
        }
    }
    if let Ok(home) = env::var("HOME") {
        if !home.trim().is_empty() {
            return PathBuf::from(home)
                .join(".local")
                .join("share")
                .join("lemph-browser");
        }
    }
    PathBuf::from(".lemph-browser-data")
}

// ───────────────────────── Internal pages ─────────────────────────

/// Identify an internal `lemph://` page, accepting both friendly and actual URLs.
pub fn internal_kind(url: &str) -> Option<&'static str> {
    let raw = url.trim();
    if raw.is_empty() {
        return None;
    }
    let parsed = match Url::parse(raw) {
        Ok(u) => u,
        Err(_) => return None,
    };
    let scheme = parsed.scheme().to_ascii_lowercase();
    let host = parsed.host_str().unwrap_or("").to_ascii_lowercase();
    let path = parsed.path().to_ascii_lowercase();
    let is_lemph_scheme = scheme == "lemph";
    let is_custom_host = host == "lemph.localhost";
    if !is_lemph_scheme && !is_custom_host {
        return None;
    }
    let host_or_path = if host == "localhost" || host.is_empty() {
        path.as_str()
    } else if is_custom_host {
        path.as_str()
    } else {
        host.as_str()
    };
    let key = host_or_path.trim_matches('/');
    if key == "newtab" || key == "newtab/" || key == "start.html" || key == "start" {
        Some("newtab")
    } else if key == "settings" || key == "settings.html" {
        Some("settings")
    } else if key == "history" || key == "history.html" {
        Some("history")
    } else if key == "bookmarks" || key == "bookmarks.html" {
        Some("bookmarks")
    } else if key == "downloads" || key == "downloads.html" {
        Some("downloads")
    } else if key == "extensions" || key == "extensions.html" {
        Some("extensions")
    } else if key == "passwords" || key == "passwords.html" {
        Some("passwords")
    } else {
        None
    }
}

pub fn friendly_url(url: &str) -> String {
    match internal_kind(url) {
        Some("newtab") => NEWTAB_FRIENDLY.to_string(),
        Some("settings") => SETTINGS_FRIENDLY.to_string(),
        Some("history") => HISTORY_FRIENDLY.to_string(),
        Some("bookmarks") => BOOKMARKS_FRIENDLY.to_string(),
        Some("downloads") => DOWNLOADS_FRIENDLY.to_string(),
        Some("extensions") => EXTENSIONS_FRIENDLY.to_string(),
        Some("passwords") => PASSWORDS_FRIENDLY.to_string(),
        _ => url.trim().to_string(),
    }
}

pub fn actual_url(url: &str) -> String {
    match internal_kind(url) {
        Some("newtab") => NEWTAB_ACTUAL.to_string(),
        Some("settings") => SETTINGS_ACTUAL.to_string(),
        Some("history") => HISTORY_ACTUAL.to_string(),
        Some("bookmarks") => BOOKMARKS_ACTUAL.to_string(),
        Some("downloads") => DOWNLOADS_ACTUAL.to_string(),
        Some("extensions") => EXTENSIONS_ACTUAL.to_string(),
        Some("passwords") => PASSWORDS_ACTUAL.to_string(),
        _ => url.trim().to_string(),
    }
}

pub fn internal_title(url: &str) -> Option<&'static str> {
    match internal_kind(url) {
        Some("newtab") => Some("New Tab"),
        Some("settings") => Some("Settings"),
        Some("history") => Some("History"),
        Some("bookmarks") => Some("Bookmarks"),
        Some("downloads") => Some("Downloads"),
        Some("extensions") => Some("Extensions"),
        Some("passwords") => Some("Passwords"),
        _ => None,
    }
}

pub fn omnibox_text(url: &str) -> String {
    let stored = friendly_url(url);
    if stored == NEWTAB_FRIENDLY {
        String::new()
    } else {
        stored
    }
}

pub fn is_web_url(url: &str) -> bool {
    match Url::parse(url.trim()) {
        Ok(u) => matches!(u.scheme(), "http" | "https") && u.host_str().is_some(),
        Err(_) => false,
    }
}

pub fn origin_of(url: &str) -> Option<String> {
    let parsed = Url::parse(url.trim()).ok()?;
    if !matches!(parsed.scheme(), "http" | "https") {
        return None;
    }
    let host = parsed.host_str()?;
    let scheme = parsed.scheme();
    let port = parsed.port().map(|p| format!(":{}", p)).unwrap_or_default();
    Some(format!("{}://{}{}", scheme, host, port))
}

pub fn host_of(url: &str) -> String {
    match Url::parse(url.trim()) {
        Ok(u) => {
            let host = u.host_str().unwrap_or("").to_string();
            host.strip_prefix("www.").unwrap_or(&host).to_string()
        }
        Err(_) => String::new(),
    }
}

pub fn fallback_title(url: &str) -> String {
    if let Some(title) = internal_title(url) {
        return title.to_string();
    }
    let host = host_of(url);
    if !host.is_empty() {
        host
    } else {
        "New Tab".to_string()
    }
}

// ───────────────────────── Search & omnibox ─────────────────────────

fn encode_query(query: &str) -> String {
    url::form_urlencoded::byte_serialize(query.trim().as_bytes()).collect()
}

pub fn search_url(template: &str, query: &str) -> String {
    let encoded = encode_query(query);
    let tpl = template.trim();
    let tpl = if tpl.is_empty() {
        DEFAULT_SEARCH_URL
    } else {
        tpl
    };
    if tpl.contains("{query}") {
        tpl.replace("{query}", &encoded)
    } else if tpl.contains("{searchTerms}") {
        tpl.replace("{searchTerms}", &encoded)
    } else if tpl.contains("%s") {
        tpl.replace("%s", &encoded)
    } else {
        format!("{}{}", tpl, encoded)
    }
}

fn parse_host_like(raw: &str) -> Option<String> {
    if raw.is_empty()
        || raw.chars().any(|c| c.is_whitespace())
        || raw.contains('@')
        || raw.starts_with('.')
        || raw.ends_with('.')
    {
        return None;
    }
    let host_part = raw.split('/').next().unwrap_or(raw);
    let host_only = host_part.split(':').next().unwrap_or(host_part);
    if host_part.eq_ignore_ascii_case("localhost")
        || host_part.to_ascii_lowercase().starts_with("localhost:")
        || host_only.parse::<Ipv4Addr>().is_ok()
        || host_part.starts_with("[::1]")
    {
        return Some(format!("http://{}", raw));
    }
    if host_only.contains('.') && host_only.split('.').all(|label| !label.is_empty()) {
        return Some(format!("https://{}", raw));
    }
    None
}

/// Turn whatever the user typed into a URL or a Lemph search URL.
pub fn normalize_input(raw: &str, search_template: &str) -> String {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return NEWTAB_FRIENDLY.to_string();
    }
    if let Some(kind) = internal_kind(trimmed) {
        return match kind {
            "newtab" => NEWTAB_FRIENDLY.to_string(),
            "settings" => SETTINGS_FRIENDLY.to_string(),
            "history" => HISTORY_FRIENDLY.to_string(),
            _ => trimmed.to_string(),
        };
    }
    if let Ok(parsed) = Url::parse(trimmed) {
        if matches!(parsed.scheme(), "http" | "https") && parsed.host_str().is_some() {
            return parsed.to_string();
        }
    }
    if trimmed.contains(char::is_whitespace) {
        return search_url(search_template, trimmed);
    }
    if let Some(candidate) = parse_host_like(trimmed) {
        if let Ok(parsed) = Url::parse(&candidate) {
            if parsed.host_str().is_some() {
                return parsed.to_string();
            }
        }
    }
    search_url(search_template, trimmed)
}

/// Build a private search URL whose query lives only in the fragment. Fragments
/// are never sent to the web server in HTTP requests or access logs; the Lemph
/// results page reads the fragment, clears it, and encrypts the query with the
/// server's public key before POSTing it.
pub fn private_search_url(query: &str) -> String {
    format!(
        "https://lemph.stary.lol/search#q={}",
        encode_query(query.trim())
    )
}

/// Like `normalize_input`, but search queries go to the encrypted private search page.
pub fn normalize_private_input(raw: &str) -> String {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return NEWTAB_FRIENDLY.to_string();
    }
    if let Some(kind) = internal_kind(trimmed) {
        return match kind {
            "newtab" => NEWTAB_FRIENDLY.to_string(),
            "settings" => SETTINGS_FRIENDLY.to_string(),
            "history" => HISTORY_FRIENDLY.to_string(),
            _ => friendly_url(trimmed),
        };
    }
    if let Ok(parsed) = Url::parse(trimmed) {
        if matches!(parsed.scheme(), "http" | "https") && parsed.host_str().is_some() {
            return private_search_from_url(trimmed).unwrap_or_else(|| parsed.to_string());
        }
    }
    if let Some(candidate) = parse_host_like(trimmed) {
        if let Ok(parsed) = Url::parse(&candidate) {
            if parsed.host_str().is_some() {
                return parsed.to_string();
            }
        }
    }
    private_search_url(trimmed)
}

/// Convert a Lemph `/search?q=...` URL into the fragment-based private search URL.
pub fn private_search_from_url(raw: &str) -> Option<String> {
    let parsed = Url::parse(raw.trim()).ok()?;
    if !matches!(parsed.scheme(), "http" | "https") {
        return None;
    }
    let host = parsed.host_str()?.to_ascii_lowercase();
    if host != "lemph.stary.lol" && !host.ends_with(".lemph.stary.lol") {
        return None;
    }
    let path = parsed.path().trim_end_matches('/');
    if path != "/search" && path != "" {
        return None;
    }
    let mut pairs: Vec<(String, String)> = Vec::new();
    for (key, value) in parsed.query_pairs() {
        if key == "q" && !value.trim().is_empty() {
            pairs.insert(0, (key.into_owned(), value.trim().to_string()));
        } else if matches!(key.as_ref(), "tab" | "source" | "sort" | "page") && !value.is_empty() {
            pairs.push((key.into_owned(), value.into_owned()));
        }
    }
    if pairs.first().map(|(k, _)| k.as_str()) != Some("q") {
        return Some("https://lemph.stary.lol/#private=1".to_string());
    }
    let mut serializer = url::form_urlencoded::Serializer::new(String::new());
    for (key, value) in pairs {
        serializer.append_pair(&key, &value);
    }
    Some(format!("https://lemph.stary.lol/search#{}", serializer.finish()))
}

/// Upgrade plain HTTP web URLs to HTTPS unless they point at localhost.
pub fn upgrade_to_https(url: &str) -> String {
    let trimmed = url.trim();
    let Ok(mut parsed) = Url::parse(trimmed) else {
        return trimmed.to_string();
    };
    if parsed.scheme() != "http" {
        return parsed.to_string();
    }
    let host = parsed.host_str().unwrap_or("").trim_matches(|c| c == '[' || c == ']');
    if matches!(host, "localhost" | "127.0.0.1" | "::1") {
        return parsed.to_string();
    }
    if parsed.set_scheme("https").is_ok() {
        parsed.to_string()
    } else {
        trimmed.to_string()
    }
}

/// SHA-256 used for extension package integrity checks.
pub fn sha256_bytes(data: &[u8]) -> [u8; 32] {
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
    ];
    let mut state: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];
    let bit_len = (data.len() as u64).wrapping_mul(8);
    let mut msg = data.to_vec();
    msg.push(0x80);
    while msg.len() % 64 != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());
    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([chunk[i * 4], chunk[i * 4 + 1], chunk[i * 4 + 2], chunk[i * 4 + 3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let (mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut h) =
            (state[0], state[1], state[2], state[3], state[4], state[5], state[6], state[7]);
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = h.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);
            h = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }
        state[0] = state[0].wrapping_add(a);
        state[1] = state[1].wrapping_add(b);
        state[2] = state[2].wrapping_add(c);
        state[3] = state[3].wrapping_add(d);
        state[4] = state[4].wrapping_add(e);
        state[5] = state[5].wrapping_add(f);
        state[6] = state[6].wrapping_add(g);
        state[7] = state[7].wrapping_add(h);
    }
    let mut out = [0u8; 32];
    for (i, word) in state.iter().enumerate() {
        out[i * 4..i * 4 + 4].copy_from_slice(&word.to_be_bytes());
    }
    out
}

pub fn sha256_hex(data: &[u8]) -> String {
    sha256_bytes(data).iter().map(|byte| format!("{byte:02x}")).collect()
}

pub fn extension_files_checksum(files: &[(String, String)]) -> String {
    let mut sorted = files.to_vec();
    sorted.sort_by(|a, b| a.0.cmp(&b.0));
    let mut payload = Vec::new();
    for (name, content) in sorted {
        payload.extend_from_slice(name.as_bytes());
        payload.push(b'\n');
        payload.extend_from_slice(content.as_bytes());
        payload.push(b'\n');
    }
    sha256_hex(&payload)
}

fn valid_extension_id(id: &str) -> bool {
    let len = id.len();
    if !(2..=48).contains(&len) {
        return false;
    }
    let bytes = id.as_bytes();
    if !bytes[0].is_ascii_alphanumeric() || !bytes[len - 1].is_ascii_alphanumeric() {
        return false;
    }
    bytes.iter().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || *b == b'-')
}

fn valid_package_file(name: &str) -> bool {
    if name.is_empty() || name.len() > 80 || name.contains('/') || name.contains('\\') || name.contains("..") {
        return false;
    }
    if name.starts_with('.') {
        return false;
    }
    if !name.chars().all(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | '-')) {
        return false;
    }
    name.ends_with(".json") || name.ends_with(".js") || name.ends_with(".css")
}

fn contains_risky_script(content: &str) -> bool {
    let lower = content.to_ascii_lowercase();
    [
        "eval(", "new function", "document.cookie", "xmlhttprequest", "fetch(",
        "websocket(", "sendbeacon(",
    ]
    .iter()
    .any(|needle| lower.contains(needle))
}

/// Validate and install an extension bundle downloaded from the store.
pub fn install_store_bundle(config_dir: &Path, raw_bundle: &str) -> Result<String, String> {
    let bundle: serde_json::Value = serde_json::from_str(raw_bundle).map_err(|_| "Invalid extension bundle.".to_string())?;
    let id = bundle.get("id").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
    if !valid_extension_id(&id) {
        return Err("Invalid extension id.".to_string());
    }
    let name = bundle.get("name").and_then(|v| v.as_str()).unwrap_or("").trim().chars().take(80).collect::<String>();
    let version = bundle.get("version").and_then(|v| v.as_str()).unwrap_or("").trim().chars().take(24).collect::<String>();
    let description = bundle.get("description").and_then(|v| v.as_str()).unwrap_or("").trim().chars().take(300).collect::<String>();
    if name.is_empty() || version.is_empty() || description.is_empty() {
        return Err("Extension bundle is missing name, version, or description.".to_string());
    }
    let matches: Vec<String> = bundle
        .get("matches")
        .and_then(|v| v.as_array())
        .map(|items| items.iter().filter_map(|x| x.as_str()).map(|x| x.trim().to_string()).filter(|x| !x.is_empty()).collect())
        .unwrap_or_default();
    if matches.is_empty() {
        return Err("Extension bundle has no match patterns.".to_string());
    }
    let run_at = bundle.get("runAt").and_then(|v| v.as_str()).unwrap_or("document_end");
    let run_at = if run_at == "document_start" { "document_start" } else { "document_end" };
    let checksum = bundle.get("checksum").and_then(|v| v.as_str()).unwrap_or("").trim().to_ascii_lowercase();
    let files_obj = bundle.get("files").and_then(|v| v.as_object()).ok_or_else(|| "Extension bundle has no files.".to_string())?;
    if files_obj.is_empty() || files_obj.len() > 12 {
        return Err("Extension bundle has an invalid number of files.".to_string());
    }
    let mut files: Vec<(String, String)> = Vec::new();
    let mut total = 0usize;
    for (file_name, value) in files_obj {
        if !valid_package_file(file_name) {
            return Err(format!("Unsafe extension file path: {file_name}"));
        }
        let content = value.as_str().ok_or_else(|| format!("Extension file is not text: {file_name}"))?;
        if content.len() > 512 * 1024 {
            return Err(format!("Extension file is too large: {file_name}"));
        }
        total += content.len();
        if total > 1024 * 1024 {
            return Err("Extension bundle is too large.".to_string());
        }
        if file_name.ends_with(".js") || file_name.ends_with(".css") {
            if contains_risky_script(content) {
                return Err(format!("Extension checker rejected risky script pattern in {file_name}."));
            }
        }
        files.push((file_name.clone(), content.to_string()));
    }
    let manifest_text = files
        .iter()
        .find(|(name, _)| name == "manifest.json")
        .map(|(_, content)| content.clone())
        .ok_or_else(|| "Extension bundle is missing manifest.json.".to_string())?;
    let manifest: serde_json::Value = serde_json::from_str(&manifest_text).map_err(|_| "manifest.json is invalid.".to_string())?;
    let field = |key: &str| manifest.get(key).and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
    if field("name") != name || field("version") != version || field("description") != description {
        return Err("Extension manifest does not match package metadata.".to_string());
    }
    let manifest_matches: Vec<String> = manifest
        .get("matches")
        .and_then(|v| v.as_array())
        .map(|items| items.iter().filter_map(|x| x.as_str()).map(|x| x.trim().to_string()).collect())
        .unwrap_or_default();
    if manifest_matches != matches {
        return Err("Extension manifest match patterns do not match package metadata.".to_string());
    }
    let manifest_run_at = manifest
        .get("runAt")
        .and_then(|v| v.as_str())
        .unwrap_or("document_end")
        .trim();
    if manifest_run_at != run_at {
        return Err("Extension manifest runAt does not match package metadata.".to_string());
    }
    for key in ["js", "css"] {
        if let Some(items) = manifest.get(key).and_then(|v| v.as_array()) {
            for item in items {
                let file_name = item.as_str().unwrap_or("");
                if !files.iter().any(|(name, _)| name == file_name) {
                    return Err(format!("Extension manifest references a missing file: {file_name}"));
                }
            }
        }
    }
    let actual = extension_files_checksum(&files);
    if checksum.is_empty() || actual != checksum {
        return Err("Extension checksum does not match package contents.".to_string());
    }
    let ext_dir = extensions_dir(config_dir);
    fs::create_dir_all(&ext_dir).map_err(|err| err.to_string())?;
    let target = ext_dir.join(&id);
    let temp = ext_dir.join(format!(".install-{id}-{}", std::process::id()));
    let _ = fs::remove_dir_all(&temp);
    fs::create_dir_all(&temp).map_err(|err| err.to_string())?;
    for (file_name, content) in &files {
        if let Err(err) = fs::write(temp.join(file_name), content) {
            let _ = fs::remove_dir_all(&temp);
            return Err(err.to_string());
        }
    }
    if target.exists() {
        if let Err(err) = fs::remove_dir_all(&target) {
            let _ = fs::remove_dir_all(&temp);
            return Err(err.to_string());
        }
    }
    if let Err(err) = fs::rename(&temp, &target) {
        let _ = fs::remove_dir_all(&temp);
        return Err(err.to_string());
    }
    Ok(name)
}

// ───────────────────────── Settings ─────────────────────────

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", default)]
pub struct Settings {
    pub theme: String,
    pub search_url: String,
    pub new_tab_url: String,
    pub show_sidebar: bool,
    pub restore_session: bool,
    pub ad_blocking: bool,
    pub tracker_blocking: bool,
    pub https_only: bool,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            theme: "system".to_string(),
            search_url: DEFAULT_SEARCH_URL.to_string(),
            new_tab_url: String::new(),
            show_sidebar: true,
            restore_session: true,
            ad_blocking: true,
            tracker_blocking: true,
            https_only: true,
        }
    }
}

pub fn effective_theme(theme: &str, private_mode: bool) -> String {
    if private_mode {
        "dark".to_string()
    } else {
        theme.to_string()
    }
}

pub fn validate_search_url(raw: &str) -> Result<String, String> {
    let value = raw.trim();
    if value.is_empty() {
        return Err("Search URL cannot be empty.".to_string());
    }
    if !value.contains("{query}") && !value.contains("{searchTerms}") && !value.contains("%s") {
        return Err("Search URL must include {query} where the search terms go.".to_string());
    }
    let sample = value
        .replace("{query}", "test")
        .replace("{searchTerms}", "test")
        .replace("%s", "test");
    match Url::parse(&sample) {
        Ok(u) if matches!(u.scheme(), "http" | "https") && u.host_str().is_some() => {
            Ok(value.to_string())
        }
        _ => Err("Search URL must be a valid http:// or https:// address.".to_string()),
    }
}

pub fn validate_new_tab_url(raw: &str) -> Result<String, String> {
    let value = raw.trim();
    if value.is_empty() {
        return Ok(String::new());
    }
    if internal_kind(value).is_some() {
        return Ok(friendly_url(value));
    }
    if let Ok(parsed) = Url::parse(value) {
        if matches!(parsed.scheme(), "http" | "https") && parsed.host_str().is_some() {
            return Ok(parsed.to_string());
        }
    }
    if let Some(candidate) = parse_host_like(value) {
        if let Ok(parsed) = Url::parse(&candidate) {
            if matches!(parsed.scheme(), "http" | "https") && parsed.host_str().is_some() {
                return Ok(parsed.to_string());
            }
        }
    }
    Err("New tab page must be a valid web address, or empty for the Lemph Search page.".to_string())
}

impl Settings {
    pub fn sanitize(mut self) -> Self {
        if !matches!(self.theme.as_str(), "system" | "light" | "dark") {
            self.theme = "system".to_string();
        }
        self.search_url = validate_search_url(&self.search_url)
            .unwrap_or_else(|_| DEFAULT_SEARCH_URL.to_string());
        self.new_tab_url = validate_new_tab_url(&self.new_tab_url).unwrap_or_default();
        if self.new_tab_url == NEWTAB_FRIENDLY {
            self.new_tab_url.clear();
        }
        self
    }

    pub fn privacy_config_json(&self) -> String {
        serde_json::json!({
            "adBlocking": self.ad_blocking,
            "trackerBlocking": self.tracker_blocking,
            "httpsOnly": self.https_only,
        })
        .to_string()
    }

    /// Private browsing always forces dark mode, HTTPS-only, and ad/tracker blocking.
    pub fn effective_privacy_config_json(&self, private_mode: bool) -> String {
        if private_mode {
            serde_json::json!({
                "adBlocking": true,
                "trackerBlocking": true,
                "httpsOnly": true,
            })
            .to_string()
        } else {
            self.privacy_config_json()
        }
    }

    pub fn from_json_object(value: &serde_json::Value) -> Result<Self, String> {
        let theme = value
            .get("theme")
            .and_then(|v| v.as_str())
            .unwrap_or("system")
            .trim()
            .to_ascii_lowercase();
        if !matches!(theme.as_str(), "system" | "light" | "dark") {
            return Err("Theme must be system, light, or dark.".to_string());
        }
        let search_url = validate_search_url(
            value
                .get("searchUrl")
                .and_then(|v| v.as_str())
                .unwrap_or(DEFAULT_SEARCH_URL),
        )?;
        let new_tab_url = validate_new_tab_url(
            value
                .get("newTabUrl")
                .and_then(|v| v.as_str())
                .unwrap_or(""),
        )?;
        let new_tab_url = if new_tab_url == NEWTAB_FRIENDLY {
            String::new()
        } else {
            new_tab_url
        };
        let show_sidebar = value
            .get("showSidebar")
            .and_then(|v| v.as_bool())
            .unwrap_or(true);
        let restore_session = value
            .get("restoreSession")
            .and_then(|v| v.as_bool())
            .unwrap_or(true);
        let ad_blocking = value
            .get("adBlocking")
            .and_then(|v| v.as_bool())
            .unwrap_or(true);
        let tracker_blocking = value
            .get("trackerBlocking")
            .and_then(|v| v.as_bool())
            .unwrap_or(true);
        let https_only = value
            .get("httpsOnly")
            .and_then(|v| v.as_bool())
            .unwrap_or(true);
        Ok(Self {
            theme,
            search_url,
            new_tab_url,
            show_sidebar,
            restore_session,
            ad_blocking,
            tracker_blocking,
            https_only,
        })
    }

    pub fn new_tab_stored_url(&self) -> String {
        if self.new_tab_url.trim().is_empty() {
            NEWTAB_FRIENDLY.to_string()
        } else {
            self.new_tab_url.trim().to_string()
        }
    }
}

pub fn atomic_write(path: &Path, contents: &str) -> std::io::Result<()> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let tmp = path.with_extension("tmp");
    fs::write(&tmp, contents)?;
    fs::rename(&tmp, path)?;
    Ok(())
}

pub fn load_settings(dir: &Path) -> Settings {
    let path = dir.join("settings.json");
    match fs::read_to_string(&path) {
        Ok(text) => serde_json::from_str::<Settings>(&text)
            .map(Settings::sanitize)
            .unwrap_or_default(),
        Err(_) => Settings::default(),
    }
}

pub fn save_settings(dir: &Path, settings: &Settings) -> std::io::Result<()> {
    let text = serde_json::to_string_pretty(settings).unwrap_or_else(|_| "{}".to_string());
    atomic_write(&dir.join("settings.json"), &text)
}

// ───────────────────────── History ─────────────────────────

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct HistoryEntry {
    pub url: String,
    pub title: String,
    pub visited_at: u64,
}

pub fn load_history(dir: &Path) -> Vec<HistoryEntry> {
    let path = dir.join("history.json");
    let Ok(text) = fs::read_to_string(&path) else {
        return Vec::new();
    };
    let mut entries: Vec<HistoryEntry> = serde_json::from_str(&text).unwrap_or_default();
    entries.retain(|entry| is_web_url(&entry.url));
    entries.truncate(MAX_HISTORY);
    entries
}

pub fn save_history(dir: &Path, history: &[HistoryEntry]) -> std::io::Result<()> {
    let text = serde_json::to_string(history).unwrap_or_else(|_| "[]".to_string());
    atomic_write(&dir.join("history.json"), &text)
}

/// Add or refresh a unique history entry (newest first).
pub fn add_visit(history: &mut Vec<HistoryEntry>, url: &str, title: &str) -> bool {
    if !is_web_url(url) {
        return false;
    }
    let normalized_url = url.trim().to_string();
    let clean_title = if title.trim().is_empty() {
        let cleaned = host_of(&normalized_url);
        if cleaned.is_empty() {
            "Untitled".to_string()
        } else {
            cleaned
        }
    } else {
        title.trim().to_string()
    };
    let changed = match history.first() {
        Some(first)
            if first.url == normalized_url
                && first.title == clean_title
                && now_unix().saturating_sub(first.visited_at) < 2 =>
        {
            false
        }
        _ => true,
    };
    history.retain(|entry| entry.url != normalized_url);
    history.insert(
        0,
        HistoryEntry {
            url: normalized_url,
            title: clean_title,
            visited_at: now_unix(),
        },
    );
    history.truncate(MAX_HISTORY);
    changed
}

// ───────────────────────── Session ─────────────────────────

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct SessionTab {
    pub url: String,
    pub title: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq, Eq)]
#[serde(rename_all = "camelCase", default)]
pub struct Session {
    pub tabs: Vec<SessionTab>,
    pub active: usize,
}

pub fn load_session(dir: &Path) -> Session {
    let path = dir.join("session.json");
    let Ok(text) = fs::read_to_string(&path) else {
        return Session::default();
    };
    let mut session: Session = serde_json::from_str(&text).unwrap_or_default();
    session.tabs.retain(|tab| {
        let url = tab.url.trim();
        is_web_url(url) || internal_kind(url).is_some()
    });
    session.tabs.truncate(50);
    if session.active >= session.tabs.len() {
        session.active = 0;
    }
    session
}

pub fn save_session(dir: &Path, session: &Session) -> std::io::Result<()> {
    let text = serde_json::to_string_pretty(session).unwrap_or_else(|_| "{}".to_string());
    atomic_write(&dir.join("session.json"), &text)
}

// ───────────────────────── Bookmarks ─────────────────────────

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct BookmarkEntry {
    pub url: String,
    pub title: String,
    pub created_at: u64,
}

pub fn load_bookmarks(dir: &Path) -> Vec<BookmarkEntry> {
    let path = dir.join("bookmarks.json");
    let Ok(text) = fs::read_to_string(&path) else {
        return Vec::new();
    };
    let mut entries: Vec<BookmarkEntry> = serde_json::from_str(&text).unwrap_or_default();
    entries.retain(|entry| is_web_url(&entry.url));
    entries.truncate(MAX_BOOKMARKS);
    entries
}

pub fn save_bookmarks(dir: &Path, bookmarks: &[BookmarkEntry]) -> std::io::Result<()> {
    let text = serde_json::to_string(bookmarks).unwrap_or_else(|_| "[]".to_string());
    atomic_write(&dir.join("bookmarks.json"), &text)
}

pub fn is_bookmarked(bookmarks: &[BookmarkEntry], url: &str) -> bool {
    let trimmed = url.trim();
    !trimmed.is_empty() && bookmarks.iter().any(|entry| entry.url == trimmed)
}

/// Add a bookmark if missing, or remove it if already present. Returns the new bookmarked state.
pub fn toggle_bookmark(bookmarks: &mut Vec<BookmarkEntry>, url: &str, title: &str) -> bool {
    if !is_web_url(url) {
        return false;
    }
    let trimmed = url.trim().to_string();
    if let Some(position) = bookmarks.iter().position(|entry| entry.url == trimmed) {
        bookmarks.remove(position);
        return false;
    }
    let clean_title = if title.trim().is_empty() {
        let host = host_of(&trimmed);
        if host.is_empty() {
            "Untitled".to_string()
        } else {
            host
        }
    } else {
        title.trim().to_string()
    };
    bookmarks.insert(
        0,
        BookmarkEntry {
            url: trimmed,
            title: clean_title,
            created_at: now_unix(),
        },
    );
    bookmarks.truncate(MAX_BOOKMARKS);
    true
}

// ───────────────────────── Downloads ─────────────────────────

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct DownloadItem {
    pub id: u64,
    pub url: String,
    pub filename: String,
    pub path: String,
    /// `in_progress`, `done`, or `failed`.
    pub state: String,
    pub started_at: u64,
    pub finished_at: Option<u64>,
    pub size_bytes: Option<u64>,
}

pub fn downloads_dir() -> PathBuf {
    if let Ok(value) = env::var("LEMPH_BROWSER_DOWNLOADS_DIR") {
        if !value.trim().is_empty() {
            return PathBuf::from(value);
        }
    }
    #[cfg(target_os = "windows")]
    {
        if let Ok(profile) = env::var("USERPROFILE") {
            if !profile.trim().is_empty() {
                return PathBuf::from(profile).join("Downloads");
            }
        }
    }
    if let Ok(home) = env::var("HOME") {
        if !home.trim().is_empty() {
            return PathBuf::from(home).join("Downloads");
        }
    }
    data_dir().join("downloads")
}

pub fn load_downloads(dir: &Path) -> Vec<DownloadItem> {
    let path = dir.join("downloads.json");
    let Ok(text) = fs::read_to_string(&path) else {
        return Vec::new();
    };
    let mut entries: Vec<DownloadItem> = serde_json::from_str(&text).unwrap_or_default();
    for entry in entries.iter_mut() {
        if entry.state == "in_progress" {
            entry.state = "failed".to_string();
        }
    }
    entries.truncate(MAX_DOWNLOADS);
    entries
}

pub fn save_downloads(dir: &Path, downloads: &[DownloadItem]) -> std::io::Result<()> {
    let text = serde_json::to_string(downloads).unwrap_or_else(|_| "[]".to_string());
    atomic_write(&dir.join("downloads.json"), &text)
}

pub fn sanitize_filename(name: &str) -> String {
    let base = Path::new(name)
        .file_name()
        .and_then(|value| value.to_str())
        .unwrap_or("download");
    let cleaned: String = base
        .chars()
        .map(|ch| {
            if ch.is_control() || matches!(ch, '/' | '\\' | ':' | '*' | '?' | '"' | '<' | '>' | '|')
            {
                '_'
            } else {
                ch
            }
        })
        .collect();
    let trimmed = cleaned.trim().trim_matches('.').trim();
    if trimmed.is_empty() {
        "download".to_string()
    } else {
        trimmed.chars().take(120).collect()
    }
}

pub fn unique_download_path(dir: &Path, suggested: &str) -> PathBuf {
    let filename = sanitize_filename(suggested);
    let path = Path::new(&filename);
    let stem = path
        .file_stem()
        .and_then(|value| value.to_str())
        .unwrap_or("download");
    let ext = path
        .extension()
        .and_then(|value| value.to_str())
        .map(|value| format!(".{value}"))
        .unwrap_or_default();
    let mut candidate = dir.join(&filename);
    let mut counter = 1;
    while candidate.exists() {
        candidate = dir.join(format!("{stem} ({counter}){ext}"));
        counter += 1;
    }
    candidate
}

// ───────────────────────── Password vault ─────────────────────────

const PASSWORDS_FILE: &str = "passwords.json";
const PASSWORDS_KEY_FILE: &str = "passwords.key";
const VAULT_VERSION: u32 = 1;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", default)]
pub struct PasswordEntry {
    pub id: String,
    pub origin: String,
    pub site: String,
    pub username: String,
    pub password: String,
    pub notes: String,
    pub created_at: u64,
    pub updated_at: u64,
    pub last_used_at: u64,
}

impl Default for PasswordEntry {
    fn default() -> Self {
        Self {
            id: String::new(),
            origin: String::new(),
            site: String::new(),
            username: String::new(),
            password: String::new(),
            notes: String::new(),
            created_at: 0,
            updated_at: 0,
            last_used_at: 0,
        }
    }
}

pub fn hex_encode(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

pub fn hex_decode(text: &str) -> Option<Vec<u8>> {
    let cleaned = text.trim();
    if cleaned.len() % 2 != 0 {
        return None;
    }
    let mut out = Vec::with_capacity(cleaned.len() / 2);
    let bytes = cleaned.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        let hi = (bytes[i] as char).to_digit(16)?;
        let lo = (bytes[i + 1] as char).to_digit(16)?;
        out.push(((hi << 4) | lo) as u8);
        i += 2;
    }
    Some(out)
}

/// Normalize a site URL or host to `scheme://host[:port]` for display and matching.
pub fn normalize_origin(raw: &str) -> Option<String> {
    let trimmed = raw.trim();
    if trimmed.is_empty() || trimmed.contains(char::is_whitespace) {
        return None;
    }
    let candidate = if trimmed.contains("://") {
        trimmed.to_string()
    } else if let Some(host_part) = parse_host_like(trimmed) {
        host_part
    } else {
        return None;
    };
    let parsed = Url::parse(&candidate).ok()?;
    if !matches!(parsed.scheme(), "http" | "https") {
        return None;
    }
    let host = parsed.host_str()?.to_ascii_lowercase();
    if host.is_empty() {
        return None;
    }
    let host = host.strip_prefix("www.").unwrap_or(&host).to_string();
    let port = parsed.port().map(|p| format!(":{p}")).unwrap_or_default();
    Some(format!("{}://{}{}", parsed.scheme(), host, port))
}

pub fn origin_key(raw: &str) -> Option<String> {
    let origin = normalize_origin(raw)?;
    let parsed = Url::parse(&origin).ok()?;
    let scheme = parsed.scheme().to_ascii_lowercase();
    let host = parsed.host_str()?.to_ascii_lowercase();
    let host = host.strip_prefix("www.").unwrap_or(&host).to_string();
    let port = parsed.port().map(|p| format!(":{p}")).unwrap_or_default();
    Some(format!("{scheme}://{host}{port}"))
}

fn vault_path(config_dir: &Path) -> PathBuf {
    config_dir.join(PASSWORDS_FILE)
}

fn vault_key_path(config_dir: &Path) -> PathBuf {
    config_dir.join(PASSWORDS_KEY_FILE)
}

fn load_or_create_vault_key(config_dir: &Path, create: bool) -> Result<[u8; 32], String> {
    let path = vault_key_path(config_dir);
    if let Ok(text) = fs::read_to_string(&path) {
        if let Some(bytes) = hex_decode(&text) {
            if bytes.len() == 32 {
                let mut key = [0u8; 32];
                key.copy_from_slice(&bytes);
                return Ok(key);
            }
        }
    }
    if !create {
        return Err("Password vault key is missing.".to_string());
    }
    let rng = ring::rand::SystemRandom::new();
    let mut key = [0u8; 32];
    ring::rand::SecureRandom::fill(&rng, &mut key)
        .map_err(|_| "Could not generate vault key.".to_string())?;
    let _ = fs::create_dir_all(config_dir);
    fs::write(&path, hex_encode(&key)).map_err(|err| err.to_string())?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let _ = fs::set_permissions(&path, fs::Permissions::from_mode(0o600));
    }
    Ok(key)
}

fn encrypt_vault(key: &[u8; 32], plaintext: &[u8]) -> Result<serde_json::Value, String> {
    let unbound = ring::aead::UnboundKey::new(&ring::aead::AES_256_GCM, key)
        .map_err(|_| "Could not initialize vault encryption.".to_string())?;
    let sealing_key = ring::aead::LessSafeKey::new(unbound);
    let rng = ring::rand::SystemRandom::new();
    let mut nonce_bytes = [0u8; 12];
    ring::rand::SecureRandom::fill(&rng, &mut nonce_bytes)
        .map_err(|_| "Could not generate vault nonce.".to_string())?;
    let nonce = ring::aead::Nonce::assume_unique_for_key(nonce_bytes);
    let mut in_out = plaintext.to_vec();
    sealing_key
        .seal_in_place_append_tag(nonce, ring::aead::Aad::empty(), &mut in_out)
        .map_err(|_| "Could not encrypt password vault.".to_string())?;
    Ok(serde_json::json!({
        "version": VAULT_VERSION,
        "nonce": hex_encode(&nonce_bytes),
        "data": hex_encode(&in_out),
    }))
}

fn decrypt_vault(key: &[u8; 32], envelope: &serde_json::Value) -> Result<Vec<u8>, String> {
    let nonce_hex = envelope.get("nonce").and_then(|v| v.as_str()).unwrap_or("");
    let data_hex = envelope.get("data").and_then(|v| v.as_str()).unwrap_or("");
    let nonce_vec = hex_decode(nonce_hex).ok_or_else(|| "Invalid vault nonce.".to_string())?;
    if nonce_vec.len() != 12 {
        return Err("Invalid vault nonce length.".to_string());
    }
    let mut nonce_bytes = [0u8; 12];
    nonce_bytes.copy_from_slice(&nonce_vec);
    let mut data = hex_decode(data_hex).ok_or_else(|| "Invalid vault data.".to_string())?;
    let unbound = ring::aead::UnboundKey::new(&ring::aead::AES_256_GCM, key)
        .map_err(|_| "Could not initialize vault decryption.".to_string())?;
    let opening_key = ring::aead::LessSafeKey::new(unbound);
    let nonce = ring::aead::Nonce::assume_unique_for_key(nonce_bytes);
    let plaintext = opening_key
        .open_in_place(nonce, ring::aead::Aad::empty(), &mut data)
        .map_err(|_| "Could not decrypt password vault.".to_string())?;
    Ok(plaintext.to_vec())
}

pub fn load_passwords(config_dir: &Path) -> Vec<PasswordEntry> {
    let Ok(text) = fs::read_to_string(vault_path(config_dir)) else {
        return Vec::new();
    };
    let Ok(envelope) = serde_json::from_str::<serde_json::Value>(&text) else {
        return Vec::new();
    };
    let Ok(key) = load_or_create_vault_key(config_dir, false) else {
        return Vec::new();
    };
    let Ok(plaintext) = decrypt_vault(&key, &envelope) else {
        return Vec::new();
    };
    let Ok(mut entries) = serde_json::from_slice::<Vec<PasswordEntry>>(&plaintext) else {
        return Vec::new();
    };
    entries.retain(|entry| !entry.id.is_empty() && !entry.origin.is_empty() && !entry.password.is_empty());
    entries.truncate(500);
    entries
}

pub fn save_passwords(config_dir: &Path, entries: &[PasswordEntry]) -> Result<(), String> {
    let key = load_or_create_vault_key(config_dir, true)?;
    let plaintext = serde_json::to_vec(entries).map_err(|err| err.to_string())?;
    let envelope = encrypt_vault(&key, &plaintext)?;
    let text = serde_json::to_string(&envelope).map_err(|err| err.to_string())?;
    atomic_write(&vault_path(config_dir), &text).map_err(|err| err.to_string())
}

// ───────────────────────── Extensions ─────────────────────────

#[derive(Debug, Clone)]
pub struct Extension {
    pub id: String,
    pub name: String,
    pub version: String,
    pub description: String,
    pub matches: Vec<String>,
    pub enabled: bool,
    pub run_at: String,
    pub folder: String,
    pub js_files: Vec<String>,
    pub css_files: Vec<String>,
    pub init_script: String,
}

impl Extension {
    pub fn ui_json(&self) -> serde_json::Value {
        serde_json::json!({
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "matches": self.matches,
            "enabled": self.enabled,
            "runAt": self.run_at,
            "jsFiles": self.js_files,
            "cssFiles": self.css_files,
            "folder": self.folder,
        })
    }
}

fn escape_regex_literal(text: &str) -> String {
    let mut out = String::with_capacity(text.len() + 8);
    for ch in text.chars() {
        if "\\.+?()|[]{}^$".contains(ch) {
            out.push('\\');
        }
        out.push(ch);
    }
    out
}

fn wildcard_to_regex(text: &str) -> String {
    text.split('*')
        .map(escape_regex_literal)
        .collect::<Vec<_>>()
        .join(".*")
}

/// Convert a small WebExtension-style match pattern to a JavaScript RegExp source.
pub fn match_pattern_to_regex(pattern: &str) -> String {
    let parsed = pattern.trim();
    if parsed.is_empty() || parsed == "<all_urls>" {
        return "^https?://.*$".to_string();
    }
    let (scheme, rest) = match parsed.split_once("://") {
        Some((scheme, rest)) => (scheme, rest),
        None => ("*", parsed),
    };
    let scheme_re = match scheme {
        "*" => "https?",
        "http" => "http",
        "https" => "https",
        other => return format!("^{}$", wildcard_to_regex(other)),
    };
    let (host, path) = match rest.find('/') {
        Some(index) => (&rest[..index], &rest[index..]),
        None => (rest, "/*"),
    };
    let host_re = if host == "*" {
        "[^/]+".to_string()
    } else if let Some(suffix) = host.strip_prefix("*.") {
        format!("(?:[^/]+\\.)?{}", wildcard_to_regex(suffix))
    } else {
        wildcard_to_regex(host)
    };
    let path_re = if path.is_empty() {
        ".*".to_string()
    } else {
        wildcard_to_regex(path)
    };
    format!("^{}://{}{}$", scheme_re, host_re, path_re)
}

fn build_extension_script(
    id: &str,
    matches: &[String],
    run_at: &str,
    css_source: &str,
    js_source: &str,
) -> String {
    if css_source.trim().is_empty() && js_source.trim().is_empty() {
        return String::new();
    }
    let regexes: Vec<String> = matches
        .iter()
        .map(|pattern| match_pattern_to_regex(pattern))
        .collect();
    let patterns_json = serde_json::to_string(&regexes).unwrap_or_else(|_| "[]".to_string());
    let css_json = serde_json::to_string(css_source).unwrap_or_else(|_| "\"\"".to_string());
    let id_json = serde_json::to_string(id).unwrap_or_else(|_| "\"\"".to_string());
    let run_start = run_at == "document_start";
    format!(
        r#"(function () {{
  var id = {id_json};
  var patterns = {patterns_json};
  var href = String(location.href);
  var matched = false;
  for (var i = 0; i < patterns.length; i++) {{
    try {{ if (new RegExp(patterns[i]).test(href)) {{ matched = true; break; }} }} catch (err) {{}}
  }}
  if (!matched) return;
  function injectCss() {{
    var css = {css_json};
    if (!css) return;
    if (document.querySelector('style[data-lemph-extension="' + id + '"]')) return;
    var style = document.createElement('style');
    style.setAttribute('data-lemph-extension', id);
    style.textContent = css;
    (document.head || document.documentElement).appendChild(style);
  }}
  function runJs() {{
    {js_source}
  }}
  function start() {{
    injectCss();
    try {{ runJs(); }} catch (err) {{ try {{ console.error('Lemph extension "' + id + '" error', err); }} catch (e) {{}} }}
  }}
  if ({run_start}) {{
    try {{ start(); }} catch (err) {{}}
  }} else if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', start, {{ once: true }});
  }} else {{
    start();
  }}
}})();"#
    )
}

pub fn extensions_dir(config_dir: &Path) -> PathBuf {
    config_dir.join("extensions")
}

pub fn load_extensions(config_dir: &Path) -> Vec<Extension> {
    let root = extensions_dir(config_dir);
    let _ = fs::create_dir_all(&root);
    let states: std::collections::HashMap<String, bool> =
        fs::read_to_string(config_dir.join("extensions.json"))
            .ok()
            .and_then(|text| serde_json::from_str::<serde_json::Value>(&text).ok())
            .and_then(|value| {
                value
                    .get("enabled")
                    .and_then(|entry| entry.as_object())
                    .cloned()
            })
            .map(|map| {
                map.into_iter()
                    .filter_map(|(key, value)| value.as_bool().map(|enabled| (key, enabled)))
                    .collect()
            })
            .unwrap_or_default();

    let canonical_root = fs::canonicalize(&root).unwrap_or_else(|_| root.clone());
    let mut extensions = Vec::new();
    let Ok(read_dir) = fs::read_dir(&root) else {
        return extensions;
    };
    for entry in read_dir.flatten() {
        let folder = entry.path();
        if !folder.is_dir() {
            continue;
        }
        let id = folder
            .file_name()
            .and_then(|value| value.to_str())
            .unwrap_or("")
            .to_string();
        if id.is_empty()
            || id.len() > 64
            || id.starts_with('.')
            || !id
                .chars()
                .all(|ch| ch.is_ascii_alphanumeric() || matches!(ch, '-' | '_' | '.'))
        {
            continue;
        }
        let manifest_path = folder.join("manifest.json");
        let Ok(metadata) = fs::metadata(&manifest_path) else {
            continue;
        };
        if !metadata.is_file() || metadata.len() > 64 * 1024 {
            continue;
        }
        let Ok(text) = fs::read_to_string(&manifest_path) else {
            continue;
        };
        let Ok(value) = serde_json::from_str::<serde_json::Value>(&text) else {
            continue;
        };
        let name = match value.get("name").and_then(|entry| entry.as_str()) {
            Some(name) if !name.trim().is_empty() => {
                name.trim().chars().take(80).collect::<String>()
            }
            _ => continue,
        };
        let version = value
            .get("version")
            .and_then(|entry| entry.as_str())
            .unwrap_or("0.0")
            .trim()
            .chars()
            .take(24)
            .collect::<String>();
        let description = value
            .get("description")
            .and_then(|entry| entry.as_str())
            .unwrap_or("")
            .trim()
            .chars()
            .take(240)
            .collect::<String>();
        let mut matches: Vec<String> = value
            .get("matches")
            .and_then(|entry| entry.as_array())
            .map(|items| {
                items
                    .iter()
                    .filter_map(|item| item.as_str())
                    .map(|item| item.trim().to_string())
                    .filter(|item| !item.is_empty())
                    .collect()
            })
            .unwrap_or_default();
        if matches.is_empty() {
            matches.push("<all_urls>".to_string());
        }
        let run_at_raw = value
            .get("runAt")
            .and_then(|entry| entry.as_str())
            .or_else(|| value.get("run_at").and_then(|entry| entry.as_str()))
            .unwrap_or("document_end");
        let run_at = if run_at_raw == "document_start" {
            "document_start"
        } else {
            "document_end"
        }
        .to_string();
        let canonical_folder = fs::canonicalize(&folder).unwrap_or_else(|_| folder.clone());
        let mut total_bytes = 0usize;
        let mut load_files = |key: &str| -> (Vec<String>, String) {
            let mut names = Vec::new();
            let mut combined = String::new();
            if let Some(items) = value.get(key).and_then(|entry| entry.as_array()) {
                for item in items {
                    let Some(relative) = item.as_str() else {
                        continue;
                    };
                    let relative_path = Path::new(relative);
                    if relative_path.is_absolute()
                        || relative_path.components().any(|component| {
                            matches!(
                                component,
                                std::path::Component::ParentDir
                                    | std::path::Component::RootDir
                                    | std::path::Component::Prefix(_)
                            )
                        })
                    {
                        continue;
                    }
                    let candidate = folder.join(relative_path);
                    let Ok(canonical) = fs::canonicalize(&candidate) else {
                        continue;
                    };
                    if !canonical.starts_with(&canonical_folder)
                        || !canonical.starts_with(&canonical_root)
                    {
                        continue;
                    }
                    let Ok(metadata) = fs::metadata(&canonical) else {
                        continue;
                    };
                    if !metadata.is_file()
                        || metadata.len() > MAX_EXTENSION_FILE_BYTES
                        || total_bytes + metadata.len() as usize > MAX_EXTENSION_TOTAL_BYTES
                    {
                        continue;
                    }
                    let Ok(content) = fs::read_to_string(&canonical) else {
                        continue;
                    };
                    total_bytes += content.len();
                    names.push(relative.to_string());
                    if !combined.is_empty() {
                        combined.push('\n');
                    }
                    combined.push_str(&content);
                }
            }
            (names, combined)
        };
        let (js_files, js_source) = load_files("js");
        let (css_files, css_source) = load_files("css");
        let init_script = build_extension_script(&id, &matches, &run_at, &css_source, &js_source);
        let enabled = states.get(&id).copied().unwrap_or(true);
        extensions.push(Extension {
            id,
            name,
            version,
            description,
            matches,
            enabled,
            run_at,
            folder: folder.to_string_lossy().to_string(),
            js_files,
            css_files,
            init_script,
        });
    }
    extensions.sort_by(|a, b| {
        a.name
            .to_lowercase()
            .cmp(&b.name.to_lowercase())
            .then_with(|| a.id.cmp(&b.id))
    });
    extensions.truncate(50);
    extensions
}

pub fn save_extension_states(config_dir: &Path, extensions: &[Extension]) -> std::io::Result<()> {
    let enabled: serde_json::Map<String, serde_json::Value> = extensions
        .iter()
        .map(|extension| {
            (
                extension.id.clone(),
                serde_json::Value::Bool(extension.enabled),
            )
        })
        .collect();
    let payload = serde_json::json!({ "enabled": enabled });
    let text = serde_json::to_string_pretty(&payload).unwrap_or_else(|_| "{}".to_string());
    atomic_write(&config_dir.join("extensions.json"), &text)
}

pub fn install_example_extension(config_dir: &Path) -> Result<(), String> {
    let folder = extensions_dir(config_dir).join("lemph-page-tools");
    fs::create_dir_all(&folder).map_err(|err| err.to_string())?;
    let manifest = r#"{
  "name": "Lemph Page Tools",
  "version": "1.0.0",
  "description": "Adds a small Copy page title button to matching pages.",
  "matches": ["<all_urls>"],
  "js": ["content.js"],
  "css": ["content.css"],
  "runAt": "document_end"
}
"#;
    let css = r#"#lemph-ext-page-tools {
  position: fixed;
  right: 18px;
  bottom: 18px;
  z-index: 2147483646;
  padding: 8px 12px;
  border: 1px solid #1a73e8;
  border-radius: 999px;
  background: #ffffff;
  color: #1a73e8;
  font: 600 12px/1.2 Arial, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  box-shadow: 0 2px 10px rgba(32, 33, 36, 0.22);
  cursor: pointer;
}
#lemph-ext-page-tools:hover { background: #e8f0fe; }
@media (prefers-color-scheme: dark) {
  #lemph-ext-page-tools { background: #292a2d; color: #8ab4f8; border-color: #8ab4f8; }
  #lemph-ext-page-tools:hover { background: #394457; }
}
"#;
    let js = r#"(function () {
  if (document.getElementById("lemph-ext-page-tools")) return;
  function addButton() {
    if (document.getElementById("lemph-ext-page-tools") || !document.body) return;
    var button = document.createElement("button");
    button.id = "lemph-ext-page-tools";
    button.type = "button";
    button.textContent = "Copy page title";
    button.title = "Lemph Page Tools extension";
    button.addEventListener("click", function (event) {
      event.preventDefault();
      event.stopPropagation();
      var title = document.title || location.href;
      var show = function (label) {
        button.textContent = label;
        window.setTimeout(function () { button.textContent = "Copy page title"; }, 1600);
      };
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(title).then(function () { show("Copied title"); }, function () { show("Title: " + title.slice(0, 40)); });
        } else {
          show("Title: " + title.slice(0, 40));
        }
      } catch (err) {
        show("Title: " + title.slice(0, 40));
      }
    });
    document.body.appendChild(button);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addButton, { once: true });
  else addButton();
})();
"#;
    atomic_write(&folder.join("manifest.json"), manifest).map_err(|err| err.to_string())?;
    atomic_write(&folder.join("content.css"), css).map_err(|err| err.to_string())?;
    atomic_write(&folder.join("content.js"), js).map_err(|err| err.to_string())?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn search_url_placeholders_and_encoding() {
        let out = search_url(DEFAULT_SEARCH_URL, "claude tool use");
        assert!(out.starts_with("https://lemph.stary.lol/search?q="));
        assert!(out.contains("claude"));
        assert!(out.contains("tool"));
        assert!(!out.contains(' '));
        assert_eq!(
            search_url("https://s.test/?q=%s&x=1", "a&b"),
            "https://s.test/?q=a%26b&x=1"
        );
        assert_eq!(
            search_url("https://s.test/search?q={searchTerms}", "hi"),
            "https://s.test/search?q=hi"
        );
    }

    #[test]
    fn internal_urls_round_trip() {
        assert_eq!(internal_kind("lemph://newtab"), Some("newtab"));
        assert_eq!(internal_kind(NEWTAB_ACTUAL), Some("newtab"));
        assert_eq!(internal_kind("lemph://settings"), Some("settings"));
        assert_eq!(
            internal_kind("lemph://localhost/history.html"),
            Some("history")
        );
        assert_eq!(friendly_url(NEWTAB_ACTUAL), NEWTAB_FRIENDLY);
        assert_eq!(actual_url("lemph://settings"), SETTINGS_ACTUAL);
        assert_eq!(internal_title(SETTINGS_FRIENDLY), Some("Settings"));
        assert_eq!(omnibox_text(NEWTAB_FRIENDLY), "");
        assert_eq!(omnibox_text("https://example.com/"), "https://example.com/");
        assert_eq!(internal_kind("https://example.com/start.html"), None);
    }

    #[test]
    fn normalize_input_search_and_urls() {
        let s = DEFAULT_SEARCH_URL;
        assert_eq!(normalize_input("", s), NEWTAB_FRIENDLY);
        assert!(normalize_input("youtube", s).starts_with("https://lemph.stary.lol/search?q="));
        assert!(normalize_input("python tutorial", s).contains("python"));
        assert_eq!(
            normalize_input("example.com/path", s),
            "https://example.com/path"
        );
        assert_eq!(
            normalize_input("https://example.com/a?b=1", s),
            "https://example.com/a?b=1"
        );
        assert_eq!(
            normalize_input("localhost:8110", s),
            "http://localhost:8110/"
        );
        assert_eq!(
            normalize_input("127.0.0.1:3000/x", s),
            "http://127.0.0.1:3000/x"
        );
        assert_eq!(normalize_input("lemph://settings", s), SETTINGS_FRIENDLY);
        assert_eq!(
            normalize_input("github", s).contains("lemph.stary.lol/search?q=github"),
            true
        );
        assert_eq!(private_search_url("hello world"), "https://lemph.stary.lol/search#q=hello+world");
        assert_eq!(normalize_private_input("claude tool use"), "https://lemph.stary.lol/search#q=claude+tool+use");
        assert_eq!(normalize_private_input("https://example.com/a"), "https://example.com/a");
        assert_eq!(
            private_search_from_url("https://lemph.stary.lol/search?q=space+news&tab=images").as_deref(),
            Some("https://lemph.stary.lol/search#q=space+news&tab=images")
        );
        assert!(private_search_from_url("https://example.com/search?q=x").is_none());
    }

    #[test]
    fn settings_validation() {
        let default = Settings::default().sanitize();
        assert_eq!(default.search_url, DEFAULT_SEARCH_URL);
        assert!(validate_search_url("https://s.test/?q={query}").is_ok());
        assert!(validate_search_url("https://s.test/?q=%s").is_ok());
        assert!(validate_search_url("https://s.test/search").is_err());
        assert!(validate_search_url("javascript:alert({query})").is_err());
        assert_eq!(validate_new_tab_url("").unwrap(), "");
        assert_eq!(
            validate_new_tab_url("example.com").unwrap(),
            "https://example.com/"
        );
        assert!(validate_new_tab_url("not a url").is_err());
        let parsed = Settings::from_json_object(&serde_json::json!({
            "theme": "dark",
            "searchUrl": "https://s.test/?q={query}",
            "newTabUrl": "example.com",
            "showSidebar": false,
            "restoreSession": false
        }))
        .unwrap();
        assert_eq!(parsed.theme, "dark");
        assert!(!parsed.show_sidebar);
        assert_eq!(parsed.new_tab_url, "https://example.com/");
        assert!(Settings::from_json_object(&serde_json::json!({"theme": "neon"})).is_err());
    }

    #[test]
    fn search_engine_presets_validate_and_encode() {
        let presets = [
            ("https://lemph.stary.lol/search?q={query}", "lemph.stary.lol/search?q=python+tutorial"),
            ("https://www.google.com/search?q={query}", "google.com/search?q=python+tutorial"),
            ("https://duckduckgo.com/?q={query}", "duckduckgo.com/?q=python+tutorial"),
            ("https://search.brave.com/search?q={query}", "search.brave.com/search?q=python+tutorial"),
            ("https://www.google.com/search?q={query}&client=firefox-b-d", "google.com/search?q=python+tutorial&client=firefox-b-d"),
        ];
        for (tpl, expected) in presets {
            assert_eq!(validate_search_url(tpl).unwrap(), tpl);
            let url = search_url(tpl, "python tutorial");
            assert!(url.contains(expected), "{url}");
            assert_eq!(normalize_input("python tutorial", tpl), url);
        }
        assert!(normalize_input("example.com", presets[1].0) == "https://example.com/");
    }

    #[test]
    fn portable_marker_uses_install_folder() {
        let dir = std::env::temp_dir().join(format!("lemph-portable-test-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let exe = dir.join("lemph-browser.exe");
        assert_eq!(portable_base(&exe), None);
        std::fs::write(dir.join("portable.txt"), "portable").unwrap();
        assert_eq!(portable_base(&exe), Some(dir.clone()));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn history_dedupes_and_rejects_non_web() {
        let mut h = Vec::new();
        assert!(add_visit(&mut h, "https://example.com/a", "Example A"));
        assert!(!add_visit(&mut h, "lemph://newtab", "New Tab"));
        add_visit(&mut h, "https://example.com/a", "Updated A");
        assert_eq!(h.len(), 1);
        assert_eq!(h[0].title, "Updated A");
        add_visit(&mut h, "https://example.com/b", "");
        assert_eq!(h.len(), 2);
        assert_eq!(h[0].url, "https://example.com/b");
        add_visit(&mut h, "javascript:alert(1)", "bad");
        assert_eq!(h.len(), 2);
    }

    #[test]
    fn bookmarks_toggle_and_persist() {
        let dir = std::env::temp_dir().join(format!("lemph-bookmarks-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        let mut bookmarks = load_bookmarks(&dir);
        assert!(!toggle_bookmark(
            &mut bookmarks,
            "lemph://newtab",
            "New Tab"
        ));
        assert!(bookmarks.is_empty());
        assert!(toggle_bookmark(
            &mut bookmarks,
            "https://example.com/a",
            "Example"
        ));
        assert!(is_bookmarked(&bookmarks, "https://example.com/a"));
        save_bookmarks(&dir, &bookmarks).unwrap();
        let loaded = load_bookmarks(&dir);
        assert_eq!(loaded.len(), 1);
        assert_eq!(loaded[0].title, "Example");
        let mut loaded = loaded;
        assert!(!toggle_bookmark(
            &mut loaded,
            "https://example.com/a",
            "Example"
        ));
        assert!(loaded.is_empty());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn download_filenames_are_safe_and_unique() {
        assert_eq!(sanitize_filename("../evil.txt"), "evil.txt");
        assert_eq!(sanitize_filename("a/b:c?.txt"), "b_c_.txt");
        assert_eq!(sanitize_filename("..."), "download");
        let dir = std::env::temp_dir().join(format!("lemph-downloads-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        let first = unique_download_path(&dir, "report.pdf");
        assert_eq!(first.file_name().unwrap(), "report.pdf");
        fs::write(&first, b"x").unwrap();
        let second = unique_download_path(&dir, "report.pdf");
        assert_eq!(second.file_name().unwrap(), "report (1).pdf");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn extension_patterns_and_loading() {
        let all = match_pattern_to_regex("<all_urls>");
        assert!(all.starts_with("^https?://"));
        let sub = match_pattern_to_regex("*://*.example.com/*");
        assert!(sub.contains("https?"));
        assert!(sub.contains("example\\.com"));
        assert!(sub.contains("/.*$"));
        let https_only = match_pattern_to_regex("https://example.com/docs/*");
        assert!(https_only.starts_with("^https://example\\.com/docs/.*$"));

        let dir = std::env::temp_dir().join(format!("lemph-ext-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        install_example_extension(&dir).unwrap();
        let loaded = load_extensions(&dir);
        assert_eq!(loaded.len(), 1);
        assert_eq!(loaded[0].id, "lemph-page-tools");
        assert_eq!(loaded[0].name, "Lemph Page Tools");
        assert!(loaded[0].enabled);
        assert!(loaded[0].init_script.contains("document.readyState"));
        assert!(loaded[0].init_script.contains("Copy page title"));
        let mut loaded = loaded;
        loaded[0].enabled = false;
        save_extension_states(&dir, &loaded).unwrap();
        let reloaded = load_extensions(&dir);
        assert_eq!(reloaded.len(), 1);
        assert!(!reloaded[0].enabled);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn https_upgrade_and_privacy_defaults() {
        assert_eq!(upgrade_to_https("http://example.com/a?b=1"), "https://example.com/a?b=1");
        assert_eq!(upgrade_to_https("https://example.com/"), "https://example.com/");
        assert_eq!(upgrade_to_https("http://localhost:8110/"), "http://localhost:8110/");
        assert_eq!(upgrade_to_https("http://127.0.0.1:3000/x"), "http://127.0.0.1:3000/x");
        let defaults = Settings::default();
        assert!(defaults.ad_blocking && defaults.tracker_blocking && defaults.https_only);
        let parsed = Settings::from_json_object(&serde_json::json!({
            "adBlocking": false,
            "trackerBlocking": false,
            "httpsOnly": false
        }))
        .unwrap();
        assert!(!parsed.ad_blocking && !parsed.tracker_blocking && !parsed.https_only);
        assert_eq!(effective_theme("light", true), "dark");
        assert_eq!(effective_theme("system", false), "system");
        let forced: serde_json::Value = serde_json::from_str(&Settings::default().effective_privacy_config_json(true)).unwrap();
        assert_eq!(forced["adBlocking"], true);
        assert_eq!(forced["trackerBlocking"], true);
        assert_eq!(forced["httpsOnly"], true);
        let custom = Settings { ad_blocking: false, tracker_blocking: false, https_only: false, ..Settings::default() };
        let relaxed: serde_json::Value = serde_json::from_str(&custom.effective_privacy_config_json(false)).unwrap();
        assert_eq!(relaxed["httpsOnly"], false);
        let forced_custom: serde_json::Value = serde_json::from_str(&custom.effective_privacy_config_json(true)).unwrap();
        assert_eq!(forced_custom["httpsOnly"], true);
    }

    #[test]
    fn sha256_vectors_and_store_install() {
        assert_eq!(sha256_hex(b""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
        assert_eq!(sha256_hex(b"abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
        let dir = std::env::temp_dir().join(format!("lemph-store-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        let files = vec![
            ("manifest.json".to_string(), r#"{"name":"Store Test","version":"1.0.0","description":"A test extension.","matches":["<all_urls>"],"js":["content.js"],"runAt":"document_end"}"#.to_string()),
            ("content.js".to_string(), "(function(){document.title = document.title;})();".to_string()),
        ];
        let checksum = extension_files_checksum(&files);
        let mut files_obj = serde_json::Map::new();
        for (name, content) in &files {
            files_obj.insert(name.clone(), serde_json::Value::String(content.clone()));
        }
        let mut bundle = serde_json::json!({
            "id": "store-test",
            "name": "Store Test",
            "version": "1.0.0",
            "description": "A test extension.",
            "matches": ["<all_urls>"],
            "runAt": "document_end",
            "files": files_obj,
            "checksum": checksum
        });
        let raw = bundle.to_string();
        assert_eq!(install_store_bundle(&dir, &raw).unwrap(), "Store Test");
        let loaded = load_extensions(&dir);
        assert!(loaded.iter().any(|ext| ext.id == "store-test" && ext.name == "Store Test"));
        let mut tampered = bundle.clone();
        tampered["checksum"] = serde_json::Value::String("0".repeat(64));
        assert!(install_store_bundle(&dir, &tampered.to_string()).is_err());
        bundle["files"]["../evil.js"] = serde_json::Value::String("bad".to_string());
        assert!(install_store_bundle(&dir, &bundle.to_string()).is_err());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn password_vault_roundtrip_and_origin_matching() {
        let dir = std::env::temp_dir().join(format!("lemph-vault-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        assert_eq!(normalize_origin("https://www.Example.com/login?x=1").unwrap(), "https://example.com");
        assert_eq!(normalize_origin("example.com").unwrap(), "https://example.com");
        assert_eq!(origin_key("https://www.example.com/a"), origin_key("https://example.com/b"));
        assert_ne!(origin_key("https://example.com"), origin_key("https://other.example.com"));
        assert_ne!(origin_key("https://example.com"), origin_key("http://example.com"));
        assert!(origin_key("https://example.com:8443/a").unwrap().ends_with(":8443"));
        let entries = vec![PasswordEntry {
            id: "p1".to_string(),
            origin: normalize_origin("https://example.com").unwrap(),
            site: "Example".to_string(),
            username: "alice".to_string(),
            password: "correct horse battery staple".to_string(),
            notes: "test".to_string(),
            created_at: 1,
            updated_at: 1,
            last_used_at: 0,
        }];
        save_passwords(&dir, &entries).unwrap();
        let raw = fs::read_to_string(dir.join("passwords.json")).unwrap();
        assert!(!raw.contains("correct horse battery staple"));
        assert!(raw.contains("\"nonce\"") && raw.contains("\"data\""));
        let loaded = load_passwords(&dir);
        assert_eq!(loaded, entries);
        let tampered = raw.replace("\"data\":\"", "\"data\":\"00");
        fs::write(dir.join("passwords.json"), tampered).unwrap();
        assert!(load_passwords(&dir).is_empty());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn new_internal_pages_round_trip() {
        assert_eq!(internal_kind("lemph://bookmarks"), Some("bookmarks"));
        assert_eq!(internal_kind("lemph://downloads"), Some("downloads"));
        assert_eq!(internal_kind("lemph://extensions"), Some("extensions"));
        assert_eq!(internal_kind("lemph://passwords"), Some("passwords"));
        assert_eq!(friendly_url(PASSWORDS_ACTUAL), PASSWORDS_FRIENDLY);
        assert_eq!(internal_title(PASSWORDS_FRIENDLY), Some("Passwords"));
        assert_eq!(actual_url("lemph://bookmarks"), BOOKMARKS_ACTUAL);
        assert_eq!(friendly_url(EXTENSIONS_ACTUAL), EXTENSIONS_FRIENDLY);
        assert_eq!(internal_title("lemph://downloads"), Some("Downloads"));
    }
}
