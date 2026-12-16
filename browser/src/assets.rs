//! Embedded UI assets served over the `lemph://` custom protocol.

use std::borrow::Cow;
use wry::http::{header::CONTENT_TYPE, Response};

pub const ICON_RGBA: &[u8] = include_bytes!("../assets/icon-32.rgba");

const SHARED_CSS: &str = include_str!("../ui/shared.css");
const SHARED_JS: &str = include_str!("../ui/shared.js");

pub fn page_html(name: &str) -> Option<String> {
    let raw = match name {
        "sidebar.html" => include_str!("../ui/sidebar.html"),
        "toolbar.html" => include_str!("../ui/toolbar.html"),
        "start.html" => include_str!("../ui/start.html"),
        "settings.html" => include_str!("../ui/settings.html"),
        "history.html" => include_str!("../ui/history.html"),
        "bookmarks.html" => include_str!("../ui/bookmarks.html"),
        "downloads.html" => include_str!("../ui/downloads.html"),
        "extensions.html" => include_str!("../ui/extensions.html"),
        "passwords.html" => include_str!("../ui/passwords.html"),
        _ => return None,
    };
    Some(
        raw.replace("{{SHARED_CSS}}", SHARED_CSS)
            .replace("{{SHARED_JS}}", SHARED_JS),
    )
}

pub fn protocol_response(path: &str) -> Response<Cow<'static, [u8]>> {
    let clean = path.trim_start_matches('/');
    let target = if clean.is_empty() {
        "start.html"
    } else {
        clean
    };
    match page_html(target) {
        Some(html) => Response::builder()
            .status(200)
            .header(CONTENT_TYPE, "text/html; charset=utf-8")
            .header("Cache-Control", "no-store")
            .body(Cow::Owned(html.into_bytes()))
            .unwrap_or_else(|_| internal_error()),
        None => Response::builder()
            .status(404)
            .header(CONTENT_TYPE, "text/plain; charset=utf-8")
            .body(Cow::Borrowed(&b"Not found"[..]))
            .unwrap_or_else(|_| internal_error()),
    }
}

fn internal_error() -> Response<Cow<'static, [u8]>> {
    Response::builder()
        .status(500)
        .body(Cow::Borrowed(&b"Internal error"[..]))
        .expect("static error response")
}
