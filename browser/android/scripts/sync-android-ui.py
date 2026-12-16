#!/usr/bin/env python3
"""Render the shared browser UI pages into Android assets."""
from pathlib import Path

browser_root = Path(__file__).resolve().parents[2]
ui_dir = browser_root / "ui"
out_dir = browser_root / "android" / "app" / "src" / "main" / "assets" / "ui"
out_dir.mkdir(parents=True, exist_ok=True)

shared_css = (ui_dir / "shared.css").read_text(encoding="utf-8")
shared_js = (ui_dir / "shared.js").read_text(encoding="utf-8")

prelude = (
    "<script>window.ipc = { postMessage: function (message) { try { "
    "if (window.LemphAndroid && window.LemphAndroid.postMessage) "
    "window.LemphAndroid.postMessage(String(message)); } catch (err) {} } };</script>\n"
    "<style>html.android .sidebar-setting { display: none !important; }</style>"
)

pages = ["start.html", "settings.html", "history.html", "bookmarks.html", "downloads.html", "extensions.html", "passwords.html"]
for name in pages:
    html = (ui_dir / name).read_text(encoding="utf-8")
    html = html.replace("{{SHARED_CSS}}", shared_css).replace("{{SHARED_JS}}", shared_js)
    if '<meta name="viewport"' not in html:
        html = html.replace(
            '<meta charset="utf-8">',
            '<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
            1,
        )
    html = html.replace('<html lang="en" data-theme="light">', '<html lang="en" data-theme="light" class="android">', 1)
    if "<head>" in html:
        html = html.replace("<head>", "<head>\n" + prelude, 1)
    (out_dir / name).write_text(html, encoding="utf-8")
    print("rendered", name)

(out_dir / "content_init.js").write_text((ui_dir / "content_init.js").read_text(encoding="utf-8"), encoding="utf-8")
print("copied content_init.js")
