# Lemph Browser

**Lemph Browser 1.4.1** is the current release — a browser built around the **Lemph** search engine (`https://lemph.stary.lol`), available as a native **Rust desktop app for Linux and Windows** and as a native **Android app**. Version 1.4.1 adds **27 everyday sites** (bringing the index to **175 sources / 19,107 documents**), keeps **Private browsing** with dark UI and **encrypted private search**, **related searches** and **spelling fixes** on Lemph results, built-in SafeSearch, daily instant answers, the encrypted password vault, and update checks.

It is a real tabbed browser — not a web wrapper around one site — with a vertical tab sidebar (drag to reorder), page titles and favicons, an omnibox that searches Lemph by default, a Lemph Search new-tab page, daily weather/calculator/unit instant answers on Lemph results, related searches with “did you mean” spelling fixes, SafeSearch by default, a private browsing mode with encrypted search, an encrypted password vault with autofill, update checks, ad/tracker blocking, HTTPS-only mode, bookmarks, a downloads manager, lightweight local extensions, history, settings, dark/light/system themes, session restore, and new tabs for `target="_blank"` links.

Screenshots are available on the mobile-friendly gallery at **<https://lemph.stary.lol/screenshots>** with separate sections for the PC version (Linux & Windows) and the Android mobile version. The source images live in `static/screenshots/`.

---

## Features

- **Vertical tab sidebar** with tab names, favicons, loading spinners, tab count, close buttons, active-tab highlight, and **drag-to-reorder** (press and drag a tab row; the tab being moved gets a blue outline and the new order is saved). `New Tab` button (`Ctrl+T`), **History**, **Bookmarks**, **Downloads**, **Extensions**, **Passwords**, and **Settings** buttons at the bottom; the toolbar button hides/shows the sidebar.
- **Normal browser toolbar**: back, forward, reload/stop, home, omnibox (address + search), **bookmark star**, Lemph search badge, **private browsing button** (incognito mask), **privacy shield** with blocked-request count, **update button** when a newer release is available, **downloads button** with active-download badge, settings shortcut.
- **Private browsing mode**: the toolbar mask button switches the browser into a private session. Everything turns dark, a fresh private tab opens, and the new-tab panel shows **Private browsing mode**, **All data encrypted**, **Suggested ad blocker**, and **Encrypted search** (no proxy list is bundled). Desktop uses a separate private WebKit context/data directory, clears browsing data when leaving, hides history from private pages, does not save private session/download-list changes, forces HTTPS-only and ad/tracker blocking, and restores the previous normal session when toggled off. Android has the same toolbar button, forced dark colors, private tab panel, history/session guards, and clears WebView cookies/storage on toggle. In private mode, Lemph queries are routed to `/search#q=...`; the page reads and strips the fragment and sends an **RSA-OAEP encrypted** request to `/api/search/private`, so plaintext queries never appear in URLs or server logs. Suggestions and weather network lookups are disabled in encrypted private results to avoid plaintext side channels.
- **Bookmarks**: click the star in the address bar to bookmark/unbookmark the current page (stored in `bookmarks.json`, unique URLs, capped at 200). The **Bookmarks** page lists saved pages with favicons and dates; click a row to open it or the star button to remove it.
- **Downloads manager**: content WebViews intercept downloads and save files into the system Downloads folder (or `LEMPH_BROWSER_DOWNLOADS_DIR`), with automatic `file (1).ext` collision naming. The toolbar downloads button opens the **Downloads** page showing filename, size, time, path, source URL, status (Downloading… / Done / Failed), an **Open** button for completed files, per-item remove, clear list (does not delete files), and **Open downloads folder**. Download history persists in `downloads.json` (capped at 100; unfinished items are marked failed after restart).
- **Extensions**: lightweight local extensions loaded from `~/.config/lemph-browser/extensions/<id>/` (or `$LEMPH_BROWSER_CONFIG_DIR/extensions`). The **Extensions** page lists installed extensions with version, description, match patterns, script/style files, and an enable/disable toggle; buttons for **Install example extension** (creates `lemph-page-tools` with a “Copy page title” button), **Reload extensions**, **Open extensions folder**, and **Reload open pages**. Extension changes apply on page load; **Reload open pages** rebuilds open web tab WebViews so scripts/styles apply immediately. Manifest format supports `name`, `version`, `description`, `matches` (`<all_urls>` or patterns like `*://*.example.com/*`), `js`, `css`, and `runAt` (`document_end` default or `document_start`); enabled state persists in `extensions.json`.
- **Omnibox behavior**:
  - `https://…` / `http://…` → navigate directly.
  - `example.com/path`, `localhost:3000`, `127.0.0.1:8080` → open as a web address.
  - Anything else (`youtube`, `claude tool use`, `python tutorial`) → **Lemph Search** (`https://lemph.stary.lol/search?q=…`).
- **Lemph Search new-tab page**: centered Lemph logo/search pill, **Lemph Search** / **I'm Feeling Curious** buttons, example queries (including `weather London`, `15% of 80`, and `10 km to miles`), quick links (Images, Videos, News, Shopping, Books, Recipes, Travel), **Recent pages** from local history, and an **Update available** pill when a newer release is published. Shows the 1.4.1 version in the footer.
- **Related searches and spelling fixes**: Lemph results in Lemph Browser show a Related searches section of clickable chips derived from the live index. Misspelled queries such as `yotube` or `gogle` are corrected to the closest indexed term; when the typo returns no results, the page automatically shows results for the correction with a “Showing results for youtube.” notice.
- **SafeSearch**: Lemph indexes only mainstream and everyday sites, and SafeSearch stays on for search and image results. There is no saved content preference.
- **Daily instant answers**: Lemph result pages render practical cards above normal results — `weather London` / `forecast Tokyo` (Open-Meteo current conditions + three-day forecast via `/api/weather`), a safe calculator (`2+2*3`, `15% of 80`, `20% off 120`), and unit conversions (`10 km to miles`, `72 F to C`, `2 cups to ml`). These are website features, so they work in desktop and Android tabs alike; dates and phone-like queries are ignored.
- **Real page engine**: uses the platform WebView (WebKitGTK on Linux, WebView2 on Windows, WKWebView on macOS via `wry`). External sites render normally, including cookies, localStorage, forms, and media supported by the platform WebView. Each tab keeps its own WebView so page state and per-tab history survive tab switches; links (including `target="_blank"` search results) open in Lemph Browser tabs instead of leaving the app.
- **Tabs open from links**: clicking a `target="_blank"` / `window.open` link opens a new Lemph Browser tab with the destination URL and selects it.
- **History page** (`lemph://history`): local history with day grouping, text filter, per-entry remove, clear all; history is deduplicated by URL (newest first, capped at 300).
- **Ad and tracker blocking**: built-in local blocklists stop common ad and tracking hosts, hide ad slots, and show a shield in the toolbar with the number of blocked requests on the active page. Toggles for **Block ads** and **Block trackers** live in Settings; no remote lookup service is used.
- **HTTPS-only mode**: upgrades typed and clicked HTTP addresses to HTTPS (localhost excluded), blocks mixed content on Android, and shows a lock icon for HTTPS pages. Can be disabled in Settings.
- **Extension store**: the Extensions page lists checked bundles from Lemph (`lemph.stary.lol/api/extensions`) with one-click install. Installs are verified with SHA-256 checksums, path/size limits, manifest consistency checks, and a risky-script scan before files are written. The store includes Lemph Page Tools, YouTube Focus, Reading Comfort, and JSON Formatter.
- **Passwords** (`lemph://passwords`): a local password vault encrypted on disk with AES-256-GCM (`ring` on desktop, JCA on Android). Each entry stores the site origin, name, username, password, and notes; the page supports add, edit, delete, show/hide, copy username, copy password, search, and a random-password generator with length/character options and a strength meter. The vault uses a random 256-bit key in `passwords.key` beside the encrypted `passwords.json` envelope (key file is `0600` on Unix). On login pages an **Autofill password** button checks for a saved login matching the page’s exact origin and scheme; the desktop app shows a native confirmation dialog (and Android an AlertDialog) before filling the username and password fields. Pages cannot read the vault files directly.
- **Update checks**: the toolbar, Settings page, and new-tab page call `https://lemph.stary.lol/api/app/update?version=…&platform=…`. When `updateAvailable` is true, the toolbar shows an **Update x.y.z** button, Settings shows **Get update**, and the new-tab page shows an update pill; each opens the matching `/downloads/<platform>` page.
- **Settings page** (`lemph://settings`):
  - Privacy & security toggles for ad blocking, tracker blocking, and HTTPS-only mode, plus an Open passwords shortcut.
  - Search engine picker with presets for **Lemph** (default), **Google**, **DuckDuckGo**, **Brave Search**, and **Firefox (Google)**, plus a custom search URL field (`{query}`, `{searchTerms}`, or `%s`; validated; **Reset to Lemph**). The chosen engine is used for omnibox/new-tab searches in both the desktop and Android apps.
  - Theme choice also applies to Lemph search pages inside the browser, including the search box/results area, so dark mode stays dark and light stays light.
  - Theme: System / Light / Dark.
  - Show/hide the tab sidebar.
  - Restore open tabs on startup.
  - Optional custom new-tab address (empty = built-in Lemph Search page).
  - Open passwords shortcut, history count, open history, clear history.
  - Check for updates button with live status (up to date / update available).
  - About details + links to Lemph Search and Lemph's browser-setup page.
- **Persistence**: settings, browsing history, bookmarks, downloads, extensions, and the open-tab session are saved as JSON under the user's config directory; the password vault is stored as encrypted `passwords.json` with its separate `passwords.key`; WebView cookies/cache live in the data directory.
- **Keyboard shortcuts** (work on Lemph pages and external pages via an injected main-frame script):
  - `Ctrl/Cmd + T` — new tab
  - `Ctrl/Cmd + W` — close tab
  - `Ctrl/Cmd + L` — focus the omnibox
  - `Ctrl/Cmd + R` — reload
  - `Ctrl + Tab` / `Ctrl + Shift + Tab` — next / previous tab
  - `Alt + Left` / `Alt + Right` — back / forward
- **Single binary**: sidebar, toolbar, new tab, settings, history, bookmarks, downloads, and extensions pages are embedded in the executable and served over the internal `lemph://` custom protocol. No web server, Node runtime, or external assets are required at run time.

---

## Build

Requirements:

- Rust 1.92+ (2024-edition dependencies in `wry`/`tao`; tested with Rust 1.100).
- Linux: WebKitGTK 4.1 + GTK 3 development packages and `pkg-config`:
  - Debian/Ubuntu: `sudo apt install libwebkit2gtk-4.1-dev libgtk-3-dev`
  - Fedora: `sudo dnf install webkit2gtk4.1-devel gtk3-devel`
  - Arch: `sudo pacman -S webkit2gtk-4.1 gtk3`
- Windows: WebView2 Runtime (included with Windows 10/11).
- macOS: WKWebView (system).

```bash
cd browser
cargo build --release
./target/release/lemph-browser
```

Or run directly:

```bash
cargo run --release
cargo run --release -- https://lemph.stary.lol/
```

Helper scripts wrap the common Cargo commands:

```bash
./scripts/build-local.sh          # cargo build --release
./scripts/test-local.sh           # cargo test
./scripts/run-local.sh            # runs the release (or debug) binary
```

Release binary output: `target/release/lemph-browser`. Desktop entry template: `packaging/lemph-browser.desktop`; icon: `assets/icon-128.png` (install as `lemph-browser.png` in the icon theme).

### Windows (64-bit)

Build output: **`dist/lemph-browser-windows-x86_64.zip`** (also unpacked at `dist/lemph-browser-windows-x86_64/`). Extract it, keep **`WebView2Loader.dll`** next to **`lemph-browser.exe`**, and run the exe.

- Requires Windows 10/11 64-bit and the **Microsoft Edge WebView2 Runtime** (preinstalled on Windows 10/11; install the Evergreen Runtime if missing).
- The release exe uses the Windows GUI subsystem (no console window). The build is unsigned, so SmartScreen may warn — choose **More info → Run anyway**.
- Cross-build from Linux: `./scripts/build-windows.sh` (requires the `x86_64-pc-windows-gnu` Rust target and `mingw-w64`; it also copies `WebView2Loader.dll` and repacks the zip). The release build was compiled and its `--version`/`--help` CLI verified with Wine; the GUI was not run on real Windows here.

### Android

Build output: **`dist/lemph-browser-android-1.4.1.apk`** (~1.8 MB, Android 8.0+ / API 26+; signed with the standard debug key for sideloading). Android `versionCode` 7 / `versionName` 1.4.1.

```bash
cd browser/android
JAVA_HOME=/path/to/jdk ANDROID_HOME=/path/to/android-sdk ./gradlew --no-daemon assembleRelease
# or from browser/: ./scripts/build-android.sh
```

Build requirements: JDK 17–21, Android SDK Platform 35, Build Tools 35.0.0, and network/cache for AndroidX (`core`, `webkit`, `recyclerview`) + AGP 8.7.3. Gradle runs `android/scripts/sync-android-ui.py` before `preBuild` to render the shared `ui/*.html`, `shared.css`, `shared.js`, and `content_init.js` into `app/src/main/assets/ui/`.

**How the Android app is built:** Android's WebView is a Java/Kotlin framework API, so the Android app is a native Java `Activity` shell (not a Rust binary) that reuses the same embedded Lemph Browser HTML/CSS/JS pages for the new-tab, settings, history, bookmarks, downloads, extensions, and passwords screens. The password vault uses AES-256-GCM via JCA and autofill asks for confirmation in a native AlertDialog. Native Android UI provides the top toolbar (hamburger, back, forward, reload, omnibox, bookmark star), a slide-out drawer with tabs (titles, favicons, close, long-press drag reorder via `ItemRecyclerView`/`ItemTouchHelper`), and native dark/light colors. Each tab owns a lazily loaded Android `WebView`; a `@JavascriptInterface` bridge (`LemphAndroid.postMessage`) carries the same JSON commands as the desktop app (`lemph://` internal pages are mapped to `file:///android_asset/ui/*.html`). Links open new tabs through `WebChromeClient.onCreateWindow`; external `http/https` VIEW intents open in a new tab. Downloads go through Android's `DownloadManager` into the public Downloads folder; the Downloads page tracks status/size and Open uses `DownloadManager.getUriForDownloadedFile`. Extensions load from the app's private `files/extensions/` folder with the same manifest format/compiler; the example extension installer and reload/reload-pages buttons work, and "Open extensions folder" copies the path to the clipboard. Settings, history, bookmarks, downloads, extensions, and session use the same JSON file formats in app-private storage. The desktop-only "Show the tab sidebar" toggle is hidden on Android (the drawer is always available). The APK was built and inspected with `aapt2`/`apksigner`/`apkanalyzer` and exercised at runtime on an Android 11 (API 30) x86_64 emulator under software CPU emulation: launch/session restore, Lemph search from the start page, the tabs drawer, bookmarks, downloads through Android `DownloadManager`, the example extension injected into pages, settings, dark mode, omnibox Enter handling, and back/forward URL sync. The shared pages include fallbacks for older Android System WebView builds (for example WebView 83 on the Android 11 image).

### CLI

```text
lemph-browser [URL]     open URL (or search text) in a new tab on startup
lemph-browser --version
lemph-browser --help
```

---

## Project layout

```text
browser/
├── Cargo.toml / Cargo.lock
├── assets/
│   ├── icon-32.rgba        raw RGBA window icon (embedded via include_bytes!)
│   ├── icon-32.png / icon-128.png
├── packaging/lemph-browser.desktop, README-Windows.txt
├── scripts/build-local.sh, test-local.sh, run-local.sh, build-windows.sh, build-android.sh
├── android/                      Android app (Gradle project, Java WebView shell + shared UI assets)
├── dist/
│   ├── lemph-browser-linux-x86_64
│   ├── lemph-browser-windows-x86_64/ + lemph-browser-windows-x86_64.zip
│   └── lemph-browser-android-1.4.1.apk
├── target/                       Rust build output
├── src/
│   ├── main.rs             tao event loop, wry webviews, IPC actions, layout, tabs, downloads, extensions, passwords, update/privacy chrome
│   ├── model.rs            settings/history/bookmarks/downloads/extensions/password-vault/session persistence, URL normalization, tests
│   └── assets.rs           embedded UI pages + lemph:// protocol responses
└── ui/
    ├── shared.css / shared.js   theme variables, helpers, icons
    ├── sidebar.html             vertical tabs sidebar + drag reorder + footer navigation
    ├── toolbar.html             navigation toolbar + omnibox + bookmark star + downloads button
    ├── start.html               Lemph Search new-tab page + recent pages
    ├── settings.html            settings form
    ├── history.html             history page
    ├── bookmarks.html           bookmarks page
    ├── downloads.html           downloads page
    ├── extensions.html          extensions page + manifest docs
    ├── passwords.html           encrypted password vault page + generator
    └── content_init.js          page init: privacy blocking, shortcuts, password autofill button
```

### How it works

- **Three-layer window**:
  - Sidebar WebView (left, resizable with window; hidden when sidebar is off).
  - Toolbar WebView (top of remaining area).
  - Content area: one WebView per open tab, created lazily when a tab is first shown and hidden/shown when switching tabs.
- **State lives in Rust** (`BrowserApp`): tabs, active tab, settings, history, bookmarks, downloads, extensions, passwords, layout, webview handles. JS chrome surfaces never own state; they send JSON commands via `window.ipc.postMessage(...)` and receive `window.lemphUpdate(state)` calls.
- **Internal pages**: `lemph://newtab`, `lemph://settings`, `lemph://history`, `lemph://bookmarks`, `lemph://downloads`, `lemph://extensions`, `lemph://passwords`, mapped to embedded HTML files served from the custom `lemph://localhost/*.html` protocol URLs. Each exposes theme/data hooks (`lemphSetTheme`, `lemphSetHistory`, `lemphSetBookmarks`, `lemphSetDownloads`, `lemphSetExtensions`, `lemphSetPasswords`).
- **Commands** include: `new_tab`, `select_tab`, `close_tab`, `navigate`, `back`, `forward`, `reload`, `stop`, `home`, `toggle_sidebar`, `open_internal`, `search`, `open_url`, `save_settings`, `clear_history`, `remove_history`, `toggle_bookmark`, `remove_bookmark`, `get_bookmarks`, `get_downloads`, `open_download`, `remove_download`, `clear_downloads`, `open_downloads_folder`, `toggle_extension`, `reload_extensions`, `install_example_extension`, `open_extensions_folder`, `reload_pages`, `reorder_tabs`, `toggle_bookmark`, `get_passwords`, `save_password`, `delete_password`, `password_autofill_request`, plus `install_store_extension` and shortcuts from pages.
- **Downloads**: each content WebView registers `with_download_started_handler` (redirects destination to the downloads dir and sends `Action::DownloadStarted`) and `with_download_completed_handler` (sends `Action::DownloadFinished` with path/success). Chrome contexts are separate from the shared content WebContext so the browser UI's default WebKit download handler cannot override page download destinations; duplicate `DownloadStarted` events from multiple tab WebViews are deduped by in-progress path.
- **Extensions**: `load_extensions(config_dir)` reads local manifest folders, loads JS/CSS files (relative paths only, size-capped, canonicalized inside the extension folder), compiles match patterns to regexes, and builds one injection script per enabled extension. Each content WebView receives these as main-frame initialization scripts alongside the browser init script. `reload_pages` rebuilds existing web tab WebViews so newly enabled/installed extension scripts are attached.
- **Drag reorder**: sidebar JS handles `mousedown` → `mousemove` (live DOM reorder once movement exceeds 5px) → `mouseup` sending `reorder_tabs` with the new tab-id order; Rust reorders `BrowserApp.tabs`, saves session, and broadcasts state. Clicking a row without moving selects the tab.
- **WebContext layout (Linux)**: separate `sidebar`, `toolbar`, and `content` WebContexts under `~/.local/share/lemph-browser/webview/`. Each registers the `lemph://` custom protocol once (the first `content` tab WebView registers it on the shared content context; subsequent tabs reuse it so cookies/storage are shared across tabs). Windows/macOS use the shared context and register the protocol per WebView.
- **Persistence locations** (Linux defaults):
  - Settings/history/session/bookmarks/downloads/extension states: `~/.config/lemph-browser/{settings.json,history.json,session.json,bookmarks.json,downloads.json,extensions.json}`
  - Password vault: `~/.config/lemph-browser/passwords.json` (AES-256-GCM envelope) + `passwords.key` (random 256-bit key, `0600` on Unix)
  - Extensions folder: `~/.config/lemph-browser/extensions/<id>/`
  - WebView profiles: `~/.local/share/lemph-browser/webview/{sidebar,toolbar,content}/`
  - Downloads: `~/Downloads` (or `$LEMPH_BROWSER_DOWNLOADS_DIR`; falls back to data dir/downloads)
  - Override config/data with `LEMPH_BROWSER_CONFIG_DIR` / `LEMPH_BROWSER_DATA_DIR`.
  - Windows: `%APPDATA%\LemphBrowser`, `%LOCALAPPDATA%\LemphBrowser`, `%USERPROFILE%\Downloads`.
  - macOS: `~/Library/Application Support/LemphBrowser`, `~/Downloads`.

### Tests

```bash
cargo test
./scripts/test-local.sh
```

15 unit tests cover URL/omnibox normalization, portable mode, HTTPS upgrades, SHA-256 extension verification and store installs, internal `lemph://` URL mapping (including new internal pages), encrypted password-vault roundtrip/tamper fail-closed and origin+scheme matching, search URL templates/encoding, settings validation, history dedupe/rejection, bookmark toggling/persistence, download filename sanitization/uniqueness, extension match-pattern compilation, example extension install/load, and extension enabled-state persistence.

---

## Privacy

- No accounts, telemetry, ads, or analytics.
- Settings, history, session, bookmarks, download records, extension state, and the encrypted password vault stay in the local config directory; cookies and site data stay in the local WebView profile.
- Searches typed into the omnibox or Lemph new-tab page go to `https://lemph.stary.lol/search?q=…` (or the custom search URL set in Settings). Visited sites receive normal browser requests.
- History can be cleared from Settings or History, and per-entry from History. Download list clearing does not delete files.
- Extensions are loaded only from your local extensions folder and inject scripts/styles into matching pages; install only extensions you trust. They have the same access to pages as code you run in the browser.
- Private browsing keeps no history/session/download-list state, clears private WebView data on exit, and encrypts private Lemph searches with RSA-OAEP plus HTTPS. The encrypted search key lives only in the server data directory with `0600` permissions; no third-party proxies are bundled.
- Password autofill only matches the exact saved scheme, host, and port, and always asks for confirmation in a native dialog before filling. The vault key is stored locally beside the encrypted vault (restricted to the current user on Unix); anyone with access to your OS account and config folder can decrypt it, so keep device disk encryption on and lock your screen.

## Known limits

- Linux media playback depends on installed GStreamer codecs (H.264/AAC may need `gstreamer1.0-libav`/`gstreamer1.0-plugins-good`/`bad` on some distros).
- Extensions are a lightweight local system (content scripts + styles with match patterns, enable/disable, reload/reload pages, checked store installs). They are **not** Chrome/Firefox WebExtensions: no background/service workers, popup/action UI, or broad permissions APIs.
- Bookmarks are a flat list (no folders, bookmarks bar, import/export, or sync yet).
- Downloads are basic: started/completed/failed state, no pause/cancel/resume, progress percentage, or automatic checksum; "Open" and "Open downloads folder" use `xdg-open` / `open` / `cmd start`.
- The password vault is local-only (no sync, import/export, passkey support, or breach monitoring yet); new logins are added from the Passwords page rather than via an automatic save-password prompt.
- No tab groups, private windows, find-in-page UI, or DevTools toggle (debug builds still enable the WebKit inspector via wry).
- Built and verified on Linux (X11/Xvfb). Windows desktop build compiles, packages with `WebView2Loader.dll`, and its CLI runs under Wine; the Windows GUI has not been run on real Windows. macOS code paths compile in theory via the same `wry` APIs but are not built/packaged here.
- Android APK is signed with the debug key (configure a private keystore before store distribution), has no file-chooser support, and uses app-private extension and password vault storage. It was verified by build/static APK inspection and exercised on an Android 11 (API 30) x86_64 emulator with software CPU emulation (TCG, no KVM). The Android UI is Java (WebView API) reusing the same HTML/CSS/JS pages; only the Linux/Windows desktop builds are Rust.
- The new tab and internal pages are embedded; settings/history/bookmarks/downloads/extensions live in local JSON rather than SQLite.
