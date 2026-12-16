//! Lemph Browser — a lightweight desktop browser in Rust built around the
//! Lemph search engine.

#![cfg_attr(all(target_os = "windows", not(debug_assertions)), windows_subsystem = "windows")]

mod assets;
mod model;

use assets::{protocol_response, ICON_RGBA};
use model::*;
use serde_json::{json, Value};
use std::borrow::Cow;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::mpsc::{self, Receiver, Sender};
use std::sync::{Arc, Mutex};
use tao::dpi::LogicalSize as TaoLogicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy};
use tao::window::{Icon, Window, WindowBuilder};
use wry::dpi::{LogicalPosition, LogicalSize};
use wry::{NewWindowResponse, PageLoadEvent, Rect, WebContext, WebView, WebViewBuilder};

const SIDEBAR_WIDTH: f64 = 260.0;
const TOOLBAR_HEIGHT: f64 = 48.0;
const INITIAL_WIDTH: f64 = 1360.0;
const INITIAL_HEIGHT: f64 = 860.0;
const MIN_WIDTH: f64 = 860.0;
const MIN_HEIGHT: f64 = 560.0;

const CONTENT_INIT_SCRIPT: &str = include_str!("../ui/content_init.js");

#[derive(Debug)]
enum UserEvent {
    Wake,
}

#[derive(Clone, Copy, Debug)]
enum LoadPhase {
    Started,
    Finished,
}

#[derive(Debug)]
enum Action {
    ChromeIpc {
        surface: String,
        body: String,
    },
    ContentIpc {
        tab_id: u64,
        body: String,
    },
    TitleChanged {
        tab_id: u64,
        title: String,
    },
    PageLoad {
        tab_id: u64,
        phase: LoadPhase,
        url: String,
    },
    NewWindowRequest {
        tab_id: u64,
        url: String,
    },
    DownloadStarted {
        url: String,
        path: String,
    },
    DownloadFinished {
        url: String,
        path: Option<String>,
        success: bool,
    },
}

#[derive(Clone)]
struct ActionSender {
    tx: Sender<Action>,
    proxy: EventLoopProxy<UserEvent>,
}

impl ActionSender {
    fn send(&self, action: Action) {
        let _ = self.tx.send(action);
        let _ = self.proxy.send_event(UserEvent::Wake);
    }
}

#[derive(Clone, Copy, Debug)]
struct Layout {
    width: f64,
    height: f64,
    sidebar_visible: bool,
}

impl Layout {
    fn new(width: f64, height: f64, sidebar_visible: bool) -> Self {
        Self {
            width: width.max(1.0),
            height: height.max(1.0),
            sidebar_visible,
        }
    }

    fn sidebar_width(&self) -> f64 {
        if !self.sidebar_visible {
            return 0.0;
        }
        SIDEBAR_WIDTH.min((self.width * 0.38).max(190.0))
    }

    fn sidebar_bounds(&self) -> Rect {
        let width = if self.sidebar_visible {
            self.sidebar_width().max(1.0)
        } else {
            1.0
        };
        Rect {
            position: LogicalPosition::new(0.0, 0.0).into(),
            size: LogicalSize::new(width, self.height.max(1.0)).into(),
        }
    }

    fn toolbar_bounds(&self) -> Rect {
        let sidebar = self.sidebar_width();
        Rect {
            position: LogicalPosition::new(sidebar, 0.0).into(),
            size: LogicalSize::new((self.width - sidebar).max(1.0), TOOLBAR_HEIGHT).into(),
        }
    }

    fn content_bounds(&self) -> Rect {
        let sidebar = self.sidebar_width();
        Rect {
            position: LogicalPosition::new(sidebar, TOOLBAR_HEIGHT).into(),
            size: LogicalSize::new(
                (self.width - sidebar).max(1.0),
                (self.height - TOOLBAR_HEIGHT).max(1.0),
            )
            .into(),
        }
    }
}

#[derive(Clone)]
struct TabState {
    id: u64,
    url: String,
    title: String,
    loading: bool,
    favicon: Option<String>,
    blocked_count: u64,
}

impl TabState {
    fn display_title(&self) -> String {
        let trimmed = self.title.trim();
        if trimmed.is_empty() {
            fallback_title(&self.url)
        } else {
            trimmed.to_string()
        }
    }
}

#[cfg(target_os = "linux")]
struct Platform {
    fixed: gtk::Fixed,
}

#[cfg(not(target_os = "linux"))]
struct Platform;

fn create_platform(window: &Window) -> Platform {
    #[cfg(target_os = "linux")]
    {
        use gtk::prelude::*;
        use tao::platform::unix::WindowExtUnix;
        let fixed = gtk::Fixed::new();
        let vbox = window
            .default_vbox()
            .expect("tao window is missing its gtk vbox");
        vbox.pack_start(&fixed, true, true, 0);
        fixed.show_all();
        Platform { fixed }
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = window;
        Platform
    }
}

fn build_platform_webview(
    builder: WebViewBuilder<'_>,
    bounds: Rect,
    window: &Window,
    platform: &Platform,
) -> wry::Result<WebView> {
    #[cfg(target_os = "linux")]
    {
        use wry::WebViewBuilderExtUnix;
        let _ = window;
        builder.with_bounds(bounds).build_gtk(&platform.fixed)
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = platform;
        builder.with_bounds(bounds).build_as_child(window)
    }
}

fn protocol_handler(
    _id: wry::WebViewId,
    request: wry::http::Request<Vec<u8>>,
) -> wry::http::Response<Cow<'static, [u8]>> {
    protocol_response(request.uri().path())
}

#[cfg(target_os = "linux")]
fn new_webview_builder<'a>(
    context: &'a mut WebContext,
    register_protocol: bool,
) -> WebViewBuilder<'a> {
    let builder = WebViewBuilder::new_with_web_context(context);
    if register_protocol {
        builder.with_custom_protocol("lemph".to_string(), protocol_handler)
    } else {
        builder
    }
}

#[cfg(not(target_os = "linux"))]
fn new_webview_builder<'a>(
    context: &'a mut WebContext,
    _register_protocol: bool,
) -> WebViewBuilder<'a> {
    WebViewBuilder::new_with_web_context(context)
        .with_custom_protocol("lemph".to_string(), protocol_handler)
}

fn build_chrome_webview(
    context: &mut WebContext,
    platform: &Platform,
    window: &Window,
    sender: &ActionSender,
    bounds: Rect,
    file: &str,
    visible: bool,
    surface: &str,
    register_protocol: bool,
) -> wry::Result<WebView> {
    let ipc_sender = sender.clone();
    let surface_name = surface.to_string();
    let url = format!("lemph://localhost/{}", file);
    let builder = new_webview_builder(context, register_protocol)
        .with_url(url)
        .with_visible(visible)
        .with_clipboard(true)
        .with_ipc_handler(move |request| {
            ipc_sender.send(Action::ChromeIpc {
                surface: surface_name.clone(),
                body: request.body().clone(),
            });
        })
        .with_navigation_handler(|url| {
            url.starts_with("lemph://")
                || url.starts_with("http://lemph.localhost/")
                || url.starts_with("https://lemph.localhost/")
        })
        .with_new_window_req_handler(|_, _| NewWindowResponse::Deny);
    build_platform_webview(builder, bounds, window, platform)
}

fn reserve_download_path(
    dir: &Path,
    suggested: &str,
    reserved: &Arc<Mutex<HashSet<String>>>,
) -> PathBuf {
    let base = unique_download_path(dir, suggested);
    let filename = base
        .file_name()
        .and_then(|value| value.to_str())
        .unwrap_or("download")
        .to_string();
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
    let mut candidate = base;
    let mut counter = 1;
    loop {
        let key = candidate.to_string_lossy().to_string();
        let taken = reserved
            .lock()
            .map(|set| set.contains(&key))
            .unwrap_or(false);
        if !taken {
            break;
        }
        candidate = dir.join(format!("{stem} ({counter}){ext}"));
        counter += 1;
    }
    if let Ok(mut set) = reserved.lock() {
        set.insert(candidate.to_string_lossy().to_string());
    }
    candidate
}

#[allow(clippy::too_many_arguments)]
fn build_content_webview(
    context: &mut WebContext,
    platform: &Platform,
    window: &Window,
    sender: &ActionSender,
    extensions: &[Extension],
    download_reservations: Arc<Mutex<HashSet<String>>>,
    theme: &str,
    privacy_script: &str,
    tab_id: u64,
    stored_url: &str,
    bounds: Rect,
    visible: bool,
    register_protocol: bool,
) -> wry::Result<WebView> {
    let ipc_sender = sender.clone();
    let title_sender = sender.clone();
    let load_sender = sender.clone();
    let window_sender = sender.clone();
    let download_started_sender = sender.clone();
    let download_finished_sender = sender.clone();
    let url = actual_url(stored_url);
    let mut builder = new_webview_builder(context, register_protocol)
        .with_url(url)
        .with_visible(visible)
        .with_clipboard(true)
        .with_initialization_script_for_main_only(privacy_script.to_string(), true)
        .with_initialization_script_for_main_only(CONTENT_INIT_SCRIPT, true)
        .with_initialization_script_for_main_only(theme_init_script(theme), true)
        .with_ipc_handler(move |request| {
            ipc_sender.send(Action::ContentIpc {
                tab_id,
                body: request.body().clone(),
            });
        })
        .with_document_title_changed_handler(move |title| {
            title_sender.send(Action::TitleChanged { tab_id, title });
        })
        .with_on_page_load_handler(move |event, url| {
            let phase = match event {
                PageLoadEvent::Started => LoadPhase::Started,
                PageLoadEvent::Finished => LoadPhase::Finished,
            };
            load_sender.send(Action::PageLoad { tab_id, phase, url });
        })
        .with_new_window_req_handler(move |url, _features| {
            window_sender.send(Action::NewWindowRequest { tab_id, url });
            NewWindowResponse::Deny
        })
        .with_download_started_handler(move |url, path| {
            let suggested = path
                .file_name()
                .and_then(|value| value.to_str())
                .unwrap_or("download")
                .to_string();
            let dir = downloads_dir();
            let _ = fs::create_dir_all(&dir);
            let target = reserve_download_path(&dir, &suggested, &download_reservations);
            *path = target.clone();
            download_started_sender.send(Action::DownloadStarted {
                url,
                path: target.to_string_lossy().to_string(),
            });
            true
        })
        .with_download_completed_handler(move |url, path, success| {
            download_finished_sender.send(Action::DownloadFinished {
                url,
                path: path.map(|value| value.to_string_lossy().to_string()),
                success,
            });
        })
        .with_navigation_handler(|_url| true);
    for extension in extensions
        .iter()
        .filter(|extension| extension.enabled && !extension.init_script.is_empty())
    {
        builder =
            builder.with_initialization_script_for_main_only(extension.init_script.clone(), true);
    }
    build_platform_webview(builder, bounds, window, platform)
}

#[cfg(target_os = "linux")]
fn confirm_password_autofill(window: &Window, host: &str, username: &str) -> bool {
    use gtk::prelude::*;
    use tao::platform::unix::WindowExtUnix;
    let dialog = gtk::MessageDialog::new(
        Some(window.gtk_window()),
        gtk::DialogFlags::MODAL,
        gtk::MessageType::Question,
        gtk::ButtonsType::YesNo,
        "Autofill saved password?",
    );
    dialog.set_title("Lemph Browser");
    let user = if username.trim().is_empty() { "(no username)" } else { username };
    dialog.set_secondary_text(Some(&format!(
        "Fill the saved login for {host}?\nUsername: {user}"
    )));
    let response = dialog.run();
    unsafe { dialog.destroy(); }
    response == gtk::ResponseType::Yes
}

#[cfg(target_os = "windows")]
fn confirm_password_autofill(_window: &Window, host: &str, username: &str) -> bool {
    #[link(name = "user32")]
    extern "system" {
        fn MessageBoxW(
            hwnd: *mut core::ffi::c_void,
            text: *const u16,
            caption: *const u16,
            utype: u32,
        ) -> i32;
    }
    let user = if username.trim().is_empty() { "(no username)" } else { username };
    let message: Vec<u16> = format!(
        "Fill the saved login for {host}?\nUsername: {user}"
    )
    .encode_utf16()
    .chain(std::iter::once(0))
    .collect();
    let caption: Vec<u16> = "Lemph Browser".encode_utf16().chain(std::iter::once(0)).collect();
    // MB_YESNO (0x4) | MB_ICONQUESTION (0x20) | MB_SETFOREGROUND (0x10000)
    let result = unsafe {
        MessageBoxW(
            std::ptr::null_mut(),
            message.as_ptr(),
            caption.as_ptr(),
            0x4 | 0x20 | 0x10000,
        )
    };
    result == 6 // IDYES
}

#[cfg(not(any(target_os = "linux", target_os = "windows")))]
fn confirm_password_autofill(_window: &Window, _host: &str, _username: &str) -> bool {
    false
}

fn json_string(value: &str) -> String {
    serde_json::to_string(value).unwrap_or_else(|_| "\"\"".to_string())
}

fn theme_init_script(theme: &str) -> String {
    let body = if theme == "dark" || theme == "light" {
        format!("localStorage.setItem('lemph-theme',{});", json_string(theme))
    } else {
        "localStorage.removeItem('lemph-theme');".to_string()
    };
    format!(
        "(function(){{try{{if(/(^|\\.)lemph\\.stary\\.lol$/.test(location.hostname)){{{body}}}}}catch(e){{}}}})();"
    )
}

fn privacy_init_script(settings: &Settings, private_mode: bool) -> String {
    format!(
        "(function(){{try{{window.__lemphPrivacy={};}}catch(e){{}}}})();",
        settings.effective_privacy_config_json(private_mode)
    )
}

fn lemph_page_theme_script(theme: &str) -> String {
    if theme == "dark" || theme == "light" {
        let dark = theme == "dark";
        format!(
            "(function(){{try{{document.documentElement.dataset.theme={theme};localStorage.setItem('lemph-theme',{theme});var m=document.querySelector('meta[name=\"theme-color\"]');if(m)m.setAttribute('content',{color});}}catch(e){{}}}})();",
            theme = json_string(theme),
            color = json_string(if dark { "#202124" } else { "#ffffff" }),
        )
    } else {
        "(function(){try{localStorage.removeItem('lemph-theme');var d=window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';document.documentElement.dataset.theme=d;var m=document.querySelector('meta[name=\"theme-color\"]');if(m)m.setAttribute('content',d==='dark'?'#202124':'#ffffff');}catch(e){}})();".to_string()
    }
}

fn is_lemph_site_url(url: &str) -> bool {
    let host = host_of(url);
    host == "lemph.stary.lol" || host.ends_with(".lemph.stary.lol")
}

fn normalize_stored_tab_url(raw: &str, settings: &Settings) -> String {
    let trimmed = raw.trim();
    if internal_kind(trimmed).is_some() {
        return friendly_url(trimmed);
    }
    if is_web_url(trimmed) {
        let value = trimmed.to_string();
        return if settings.https_only {
            upgrade_to_https(&value)
        } else {
            value
        };
    }
    if trimmed.is_empty() || trimmed.starts_with("about:") {
        let fallback = settings.new_tab_stored_url();
        return normalize_stored_tab_url(&fallback, settings);
    }
    let value = normalize_input(trimmed, &settings.search_url);
    if settings.https_only && is_web_url(&value) {
        upgrade_to_https(&value)
    } else {
        value
    }
}

fn open_path_with_system(path: &Path) {
    #[cfg(target_os = "linux")]
    {
        let _ = Command::new("xdg-open").arg(path).spawn();
    }
    #[cfg(target_os = "macos")]
    {
        let _ = Command::new("open").arg(path).spawn();
    }
    #[cfg(target_os = "windows")]
    {
        let _ = Command::new("cmd")
            .args(["/C", "start", ""])
            .arg(path)
            .spawn();
    }
    #[cfg(not(any(target_os = "linux", target_os = "macos", target_os = "windows")))]
    {
        let _ = path;
    }
}

struct BrowserApp {
    settings: Settings,
    history: Vec<HistoryEntry>,
    bookmarks: Vec<BookmarkEntry>,
    downloads: Vec<DownloadItem>,
    extensions: Vec<Extension>,
    passwords: Vec<PasswordEntry>,
    tabs: Vec<TabState>,
    active_id: Option<u64>,
    next_id: u64,
    next_download_id: u64,
    content_protocol_registered: bool,
    extension_revision: u64,
    webview_extension_revision: HashMap<u64, u64>,
    download_reservations: Arc<Mutex<HashSet<String>>>,
    content_webviews: HashMap<u64, WebView>,
    sidebar: WebView,
    toolbar: WebView,
    window: Window,
    platform: Platform,
    layout: Layout,
    config_dir: PathBuf,
    private_mode: bool,
    private_protocol_registered: bool,
    private_backup: Option<(Vec<TabState>, Option<u64>, Vec<DownloadItem>)>,
    sender: ActionSender,
}

impl BrowserApp {
    fn current_theme(&self) -> String {
        effective_theme(&self.settings.theme, self.private_mode)
    }

    fn needs_protocol_registration(&self) -> bool {
        if self.private_mode {
            !self.private_protocol_registered
        } else {
            !self.content_protocol_registered
        }
    }

    fn mark_protocol_registered(&mut self) {
        if self.private_mode {
            self.private_protocol_registered = true;
        } else {
            self.content_protocol_registered = true;
        }
    }

    fn active_tab(&self) -> Option<&TabState> {
        let id = self.active_id?;
        self.tabs.iter().find(|tab| tab.id == id)
    }

    fn state_json(&self) -> String {
        let active = self.active_tab();
        let tabs: Vec<Value> = self
            .tabs
            .iter()
            .map(|tab| {
                json!({
                    "id": tab.id,
                    "title": tab.display_title(),
                    "url": tab.url,
                    "displayUrl": friendly_url(&tab.url),
                    "origin": origin_of(&tab.url),
                    "host": host_of(&tab.url),
                    "favicon": tab.favicon,
                    "internal": internal_kind(&tab.url),
                    "active": Some(tab.id) == self.active_id,
                    "loading": tab.loading,
                })
            })
            .collect();
        let active_json = match active {
            Some(tab) => {
                let webview = self.content_webviews.get(&tab.id);
                let can_back = webview
                    .and_then(|wv| wv.can_go_back().ok())
                    .unwrap_or(false);
                let can_forward = webview
                    .and_then(|wv| wv.can_go_forward().ok())
                    .unwrap_or(false);
                let bookmarked = is_bookmarked(&self.bookmarks, &tab.url);
                json!({
                    "id": tab.id,
                    "title": tab.display_title(),
                    "url": tab.url,
                    "displayUrl": friendly_url(&tab.url),
                    "omniboxUrl": omnibox_text(&tab.url),
                    "origin": origin_of(&tab.url),
                    "internal": internal_kind(&tab.url),
                    "loading": tab.loading,
                    "canBack": can_back,
                    "canForward": can_forward,
                    "secure": tab.url.starts_with("https://"),
                    "bookmarked": bookmarked,
                    "blockedCount": tab.blocked_count,
                    "privacyEnabled": self.private_mode || self.settings.ad_blocking || self.settings.tracker_blocking,
                    "httpsOnly": self.private_mode || self.settings.https_only,
                })
            }
            None => Value::Null,
        };
        let downloads_active = self
            .downloads
            .iter()
            .filter(|item| item.state == "in_progress")
            .count();
        let private_mode = self.private_mode;
        let theme = self.current_theme();
        let privacy_enabled = private_mode || self.settings.ad_blocking || self.settings.tracker_blocking;
        let block_ads = private_mode || self.settings.ad_blocking;
        let block_trackers = private_mode || self.settings.tracker_blocking;
        let https_only = private_mode || self.settings.https_only;
        json!({
            "theme": theme,
            "private": private_mode,
            "sidebarVisible": self.settings.show_sidebar,
            "tabs": tabs,
            "active": active_json,
            "historyCount": self.history.len(),
            "bookmarksCount": self.bookmarks.len(),
            "downloadsActive": downloads_active,
            "downloadsCount": self.downloads.len(),
            "appVersion": APP_VERSION,
            "platform": std::env::consts::OS,
            "privacyEnabled": privacy_enabled,
            "blockAds": block_ads,
            "blockTrackers": block_trackers,
            "httpsOnly": https_only,
        })
        .to_string()
    }

    fn state_script(&self) -> String {
        format!(
            "window.lemphUpdate && window.lemphUpdate({});",
            self.state_json()
        )
    }

    fn broadcast_state(&self) {
        let script = self.state_script();
        let _ = self.sidebar.evaluate_script(&script);
        let _ = self.toolbar.evaluate_script(&script);
    }

    fn send_surface_state(&self, surface: &str) {
        let script = self.state_script();
        match surface {
            "sidebar" => {
                let _ = self.sidebar.evaluate_script(&script);
            }
            "toolbar" => {
                let _ = self.toolbar.evaluate_script(&script);
            }
            _ => {}
        }
    }

    fn eval_on_tab(&self, tab_id: u64, script: &str) {
        if let Some(webview) = self.content_webviews.get(&tab_id) {
            let _ = webview.evaluate_script(script);
        }
    }

    fn persist_session(&self) {
        if self.private_mode {
            return;
        }
        let active_index = self
            .active_id
            .and_then(|id| self.tabs.iter().position(|tab| tab.id == id))
            .unwrap_or(0);
        let session = Session {
            tabs: self
                .tabs
                .iter()
                .map(|tab| SessionTab {
                    url: friendly_url(&tab.url),
                    title: tab.display_title(),
                })
                .collect(),
            active: active_index,
        };
        let _ = save_session(&self.config_dir, &session);
    }

    fn set_private_mode(
        &mut self,
        enable: bool,
        normal_context: &mut WebContext,
        private_context: &mut WebContext,
    ) {
        if enable == self.private_mode {
            return;
        }
        if enable {
            self.persist_session();
            self.private_backup = Some((self.tabs.clone(), self.active_id, self.downloads.clone()));
            self.content_webviews.clear();
            self.webview_extension_revision.clear();
            self.tabs.clear();
            self.active_id = None;
            self.downloads.clear();
            self.private_mode = true;
            self.new_tab(private_context, Some(NEWTAB_FRIENDLY.to_string()));
        } else {
            for webview in self.content_webviews.values() {
                let _ = webview.clear_all_browsing_data();
            }
            self.content_webviews.clear();
            self.webview_extension_revision.clear();
            self.tabs.clear();
            self.active_id = None;
            self.private_mode = false;
            if let Some((tabs, active, downloads)) = self.private_backup.take() {
                self.tabs = tabs;
                self.downloads = downloads;
                self.active_id = active
                    .filter(|id| self.tabs.iter().any(|tab| tab.id == *id))
                    .or_else(|| self.tabs.first().map(|tab| tab.id));
            }
            if self.tabs.is_empty() {
                self.new_tab(normal_context, Some(NEWTAB_FRIENDLY.to_string()));
            } else if let Some(id) = self.active_id {
                self.show_tab(id, normal_context, true);
                self.update_window_title();
            }
            self.persist_session();
        }
        self.broadcast_state();
    }

    fn update_window_title(&self) {
        let title = match self.active_tab() {
            Some(tab) => format!("{} - {}", tab.display_title(), APP_NAME),
            None => APP_NAME.to_string(),
        };
        self.window.set_title(&title);
    }

    fn apply_layout(&self) {
        if self.settings.show_sidebar {
            let _ = self.sidebar.set_bounds(self.layout.sidebar_bounds());
            let _ = self.sidebar.set_visible(true);
        } else {
            let _ = self.sidebar.set_visible(false);
            let _ = self.sidebar.set_bounds(self.layout.sidebar_bounds());
        }
        let _ = self.toolbar.set_bounds(self.layout.toolbar_bounds());
        if let Some(id) = self.active_id {
            if let Some(webview) = self.content_webviews.get(&id) {
                let _ = webview.set_bounds(self.layout.content_bounds());
            }
        }
    }

    fn on_resize(&mut self, width: f64, height: f64) {
        self.layout = Layout::new(width, height, self.settings.show_sidebar);
        self.apply_layout();
    }

    fn show_tab(&mut self, tab_id: u64, context: &mut WebContext, focus: bool) {
        let Some(tab) = self.tabs.iter().find(|tab| tab.id == tab_id) else {
            return;
        };
        let stored_url = tab.url.clone();
        let bounds = self.layout.content_bounds();
        if !self.content_webviews.contains_key(&tab_id) {
            let register_protocol = self.needs_protocol_registration();
            let privacy_script = privacy_init_script(&self.settings, self.private_mode);
            let theme = self.current_theme();
            match build_content_webview(
                context,
                &self.platform,
                &self.window,
                &self.sender,
                &self.extensions,
                self.download_reservations.clone(),
                &theme,
                &privacy_script,
                tab_id,
                &stored_url,
                bounds,
                true,
                register_protocol,
            ) {
                Ok(webview) => {
                    self.mark_protocol_registered();
                    self.webview_extension_revision
                        .insert(tab_id, self.extension_revision);
                    self.content_webviews.insert(tab_id, webview);
                }
                Err(err) => {
                    eprintln!("lemph-browser: could not create tab webview: {err}");
                    return;
                }
            }
        } else if let Some(webview) = self.content_webviews.get(&tab_id) {
            let _ = webview.set_bounds(bounds);
            let _ = webview.set_visible(true);
        }
        let ids: Vec<u64> = self.content_webviews.keys().copied().collect();
        for id in ids {
            if id != tab_id {
                if let Some(webview) = self.content_webviews.get(&id) {
                    let _ = webview.set_visible(false);
                }
            }
        }
        if focus {
            if let Some(webview) = self.content_webviews.get(&tab_id) {
                let _ = webview.focus();
            }
        }
    }

    fn activate_tab(&mut self, tab_id: u64, context: &mut WebContext) {
        if !self.tabs.iter().any(|tab| tab.id == tab_id) {
            return;
        }
        self.active_id = Some(tab_id);
        self.show_tab(tab_id, context, true);
        self.persist_session();
        self.update_window_title();
        self.broadcast_state();
    }

    fn new_tab(&mut self, context: &mut WebContext, stored: Option<String>) {
        let raw = if self.private_mode {
            NEWTAB_FRIENDLY.to_string()
        } else {
            stored.unwrap_or_else(|| self.settings.new_tab_stored_url())
        };
        let url = normalize_stored_tab_url(&raw, &self.settings);
        let title = internal_title(&url)
            .map(str::to_string)
            .unwrap_or_else(|| fallback_title(&url));
        let id = self.next_id;
        self.next_id += 1;
        self.tabs.push(TabState {
            id,
            url,
            title,
            loading: false,
            favicon: None,
            blocked_count: 0,
        });
        self.active_id = Some(id);
        self.show_tab(id, context, true);
        self.persist_session();
        self.update_window_title();
        self.broadcast_state();
    }

    fn close_tab(&mut self, tab_id: u64, context: &mut WebContext) {
        let Some(position) = self.tabs.iter().position(|tab| tab.id == tab_id) else {
            return;
        };
        self.tabs.remove(position);
        self.content_webviews.remove(&tab_id);
        self.webview_extension_revision.remove(&tab_id);
        let was_active = self.active_id == Some(tab_id);
        if self.tabs.is_empty() {
            self.active_id = None;
            self.new_tab(context, None);
            return;
        }
        if was_active {
            let next_index = position.min(self.tabs.len() - 1);
            let next_id = self.tabs[next_index].id;
            self.active_id = Some(next_id);
            self.show_tab(next_id, context, true);
            self.update_window_title();
        }
        self.persist_session();
        self.broadcast_state();
    }

    fn cycle_tab(&mut self, direction: i32, context: &mut WebContext) {
        if self.tabs.len() < 2 {
            return;
        }
        let Some(active_id) = self.active_id else {
            return;
        };
        let Some(index) = self.tabs.iter().position(|tab| tab.id == active_id) else {
            return;
        };
        let len = self.tabs.len() as i32;
        let next = (index as i32 + direction + len) % len;
        let next_id = self.tabs[next as usize].id;
        self.activate_tab(next_id, context);
    }

    fn navigate_tab(
        &mut self,
        tab_id: u64,
        stored_url: &str,
        context: &mut WebContext,
        focus: bool,
    ) {
        let url = normalize_stored_tab_url(stored_url, &self.settings);
        let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == tab_id) else {
            return;
        };
        let was_internal = internal_kind(&tab.url).is_some();
        let is_internal = internal_kind(&url).is_some();
        let old_origin = origin_of(&tab.url);
        let new_origin = origin_of(&url);
        tab.url = url.clone();
        tab.loading = true;
        if is_internal {
            tab.favicon = None;
            if let Some(title) = internal_title(&url) {
                tab.title = title.to_string();
            }
        } else {
            if was_internal || tab.title.trim().is_empty() {
                tab.title = String::new();
            }
            if old_origin != new_origin {
                tab.favicon = None;
            }
        }
        let actual = actual_url(&url);
        let exists = self.content_webviews.contains_key(&tab_id);
        if exists {
            if let Some(webview) = self.content_webviews.get(&tab_id) {
                let _ = webview.load_url(&actual);
            }
        }
        self.show_tab(tab_id, context, focus);
        self.persist_session();
        self.update_window_title();
        self.broadcast_state();
    }

    fn reload_tab(&mut self, tab_id: u64, context: &mut WebContext) {
        if !self.content_webviews.contains_key(&tab_id) {
            self.show_tab(tab_id, context, false);
        }
        let stale_extensions = self
            .tabs
            .iter()
            .find(|tab| tab.id == tab_id)
            .map(|tab| is_web_url(&tab.url))
            .unwrap_or(false)
            && self.content_webviews.contains_key(&tab_id)
            && self.webview_extension_revision.get(&tab_id).copied() != Some(self.extension_revision);
        if stale_extensions {
            if let Some(stored_url) = self
                .tabs
                .iter()
                .find(|tab| tab.id == tab_id)
                .map(|tab| tab.url.clone())
            {
                let bounds = self.layout.content_bounds();
                let visible = self.active_id == Some(tab_id);
                self.content_webviews.remove(&tab_id);
                let register_protocol = self.needs_protocol_registration();
                let privacy_script = privacy_init_script(&self.settings, self.private_mode);
                let theme = self.current_theme();
                match build_content_webview(
                    context,
                    &self.platform,
                    &self.window,
                    &self.sender,
                    &self.extensions,
                    self.download_reservations.clone(),
                    &theme,
                    &privacy_script,
                    tab_id,
                    &stored_url,
                    bounds,
                    visible,
                    register_protocol,
                ) {
                    Ok(webview) => {
                        self.mark_protocol_registered();
                        self.webview_extension_revision
                            .insert(tab_id, self.extension_revision);
                        self.content_webviews.insert(tab_id, webview);
                        if let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == tab_id) {
                            tab.loading = true;
                        }
                        if visible {
                            let ids: Vec<u64> = self.content_webviews.keys().copied().collect();
                            for id in ids {
                                if id != tab_id {
                                    if let Some(other) = self.content_webviews.get(&id) {
                                        let _ = other.set_visible(false);
                                    }
                                }
                            }
                            if let Some(active) = self.content_webviews.get(&tab_id) {
                                let _ = active.set_visible(true);
                                let _ = active.set_bounds(bounds);
                            }
                        }
                        self.persist_session();
                        self.update_window_title();
                        self.broadcast_state();
                        return;
                    }
                    Err(err) => {
                        eprintln!("lemph-browser: could not rebuild tab webview: {err}");
                    }
                }
            }
        }
        if let Some(webview) = self.content_webviews.get(&tab_id) {
            if webview.reload().is_ok() {
                if let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == tab_id) {
                    tab.loading = true;
                }
            }
        }
        self.broadcast_state();
    }

    fn stop_loading(&mut self) {
        if let Some(tab) = self.active_tab() {
            let id = tab.id;
            self.eval_on_tab(id, "window.stop && window.stop();");
            if let Some(tab) = self.tabs.iter_mut().find(|t| t.id == id) {
                tab.loading = false;
            }
            self.broadcast_state();
        }
    }

    fn go_back(&mut self) {
        let Some(tab) = self.active_tab() else {
            return;
        };
        let id = tab.id;
        if let Some(webview) = self.content_webviews.get(&id) {
            if webview.can_go_back().unwrap_or(false) {
                let _ = webview.go_back();
            }
        }
        self.broadcast_state();
    }

    fn go_forward(&mut self) {
        let Some(tab) = self.active_tab() else {
            return;
        };
        let id = tab.id;
        if let Some(webview) = self.content_webviews.get(&id) {
            if webview.can_go_forward().unwrap_or(false) {
                let _ = webview.go_forward();
            }
        }
        self.broadcast_state();
    }

    fn go_home(&mut self, context: &mut WebContext) {
        let target = if self.private_mode {
            NEWTAB_FRIENDLY.to_string()
        } else {
            normalize_stored_tab_url(&self.settings.new_tab_stored_url(), &self.settings)
        };
        if let Some(id) = self.active_id {
            self.navigate_tab(id, &target, context, true);
        } else {
            self.new_tab(context, Some(target));
        }
    }

    fn focus_active(&self) {
        if let Some(id) = self.active_id {
            if let Some(webview) = self.content_webviews.get(&id) {
                let _ = webview.focus();
            }
        }
    }

    fn focus_omnibox(&self) {
        let _ = self.toolbar.focus();
        let _ = self
            .toolbar
            .evaluate_script("window.lemphFocusOmnibox && window.lemphFocusOmnibox();");
    }

    fn toggle_sidebar(&mut self) {
        self.settings.show_sidebar = !self.settings.show_sidebar;
        let _ = save_settings(&self.config_dir, &self.settings);
        self.layout.sidebar_visible = self.settings.show_sidebar;
        self.apply_layout();
        self.broadcast_state();
    }

    fn open_internal_tab(&mut self, page: &str, context: &mut WebContext) {
        let stored = match page.to_ascii_lowercase().as_str() {
            "settings" => SETTINGS_FRIENDLY,
            "history" => HISTORY_FRIENDLY,
            "bookmarks" => BOOKMARKS_FRIENDLY,
            "downloads" => DOWNLOADS_FRIENDLY,
            "extensions" => EXTENSIONS_FRIENDLY,
            "passwords" => PASSWORDS_FRIENDLY,
            "newtab" => NEWTAB_FRIENDLY,
            _ => return,
        };
        if let Some(tab) = self
            .tabs
            .iter()
            .find(|tab| friendly_url(&tab.url) == stored)
        {
            let id = tab.id;
            self.activate_tab(id, context);
        } else {
            self.new_tab(context, Some(stored.to_string()));
        }
    }

    fn send_internal_data(&self, tab_id: u64, page: &str) {
        let theme_js = format!(
            "window.lemphSetTheme && window.lemphSetTheme({});",
            json_string(&self.current_theme())
        );
        self.eval_on_tab(tab_id, &theme_js);
        let private_js = format!(
            "window.lemphSetPrivate && window.lemphSetPrivate({});",
            if self.private_mode { "true" } else { "false" }
        );
        self.eval_on_tab(tab_id, &private_js);
        match page {
            "start" | "history" => {
                let history_json = if self.private_mode {
                    "[]".to_string()
                } else {
                    serde_json::to_string(&self.history).unwrap_or_else(|_| "[]".to_string())
                };
                self.eval_on_tab(
                    tab_id,
                    &format!(
                        "window.lemphSetHistory && window.lemphSetHistory({});",
                        history_json
                    ),
                );
            }
            "settings" => {
                let settings_json =
                    serde_json::to_string(&self.settings).unwrap_or_else(|_| "{}".to_string());
                self.eval_on_tab(
                    tab_id,
                    &format!(
                        "window.lemphApplySettings && window.lemphApplySettings({}, {});",
                        settings_json,
                        self.history.len()
                    ),
                );
            }
            "bookmarks" => {
                let bookmarks_json =
                    serde_json::to_string(&self.bookmarks).unwrap_or_else(|_| "[]".to_string());
                self.eval_on_tab(
                    tab_id,
                    &format!(
                        "window.lemphSetBookmarks && window.lemphSetBookmarks({});",
                        bookmarks_json
                    ),
                );
            }
            "downloads" => {
                let downloads_json =
                    serde_json::to_string(&self.downloads).unwrap_or_else(|_| "[]".to_string());
                self.eval_on_tab(
                    tab_id,
                    &format!(
                        "window.lemphSetDownloads && window.lemphSetDownloads({});",
                        downloads_json
                    ),
                );
            }
            "extensions" => self.send_extensions_to_tab(tab_id, ""),
            "passwords" => self.send_passwords_to_tab(tab_id, ""),
            _ => {}
        }
    }

    fn send_passwords_to_tab(&self, tab_id: u64, notice: &str) {
        let list = serde_json::to_string(&self.passwords).unwrap_or_else(|_| "[]".to_string());
        let script = format!(
            "window.lemphSetPasswords && window.lemphSetPasswords({}, {});",
            list,
            json_string(notice)
        );
        self.eval_on_tab(tab_id, &script);
    }

    fn send_extensions_to_tab(&self, tab_id: u64, notice: &str) {
        let list: Vec<Value> = self.extensions.iter().map(Extension::ui_json).collect();
        let list_json = serde_json::to_string(&list).unwrap_or_else(|_| "[]".to_string());
        let folder = extensions_dir(&self.config_dir);
        let script = format!(
            "window.lemphSetExtensions && window.lemphSetExtensions({}, {}, {});",
            list_json,
            json_string(&folder.to_string_lossy()),
            json_string(notice)
        );
        self.eval_on_tab(tab_id, &script);
    }

    fn internal_tab_ids(&self, kind: &str) -> Vec<u64> {
        self.tabs
            .iter()
            .filter(|tab| internal_kind(&tab.url) == Some(kind))
            .map(|tab| tab.id)
            .collect()
    }

    fn refresh_bookmark_views(&self) {
        for id in self.internal_tab_ids("bookmarks") {
            self.send_internal_data(id, "bookmarks");
        }
    }

    fn refresh_download_views(&self) {
        for id in self.internal_tab_ids("downloads") {
            self.send_internal_data(id, "downloads");
        }
    }

    fn refresh_extension_views(&self, sender_tab: Option<u64>, notice: &str) {
        for id in self.internal_tab_ids("extensions") {
            let message = if Some(id) == sender_tab { notice } else { "" };
            self.send_extensions_to_tab(id, message);
        }
    }

    fn toggle_active_bookmark(&mut self) {
        let Some(tab) = self.active_tab().cloned() else {
            return;
        };
        if !is_web_url(&tab.url) {
            return;
        }
        let _ = toggle_bookmark(&mut self.bookmarks, &tab.url, &tab.display_title());
        let _ = save_bookmarks(&self.config_dir, &self.bookmarks);
        self.refresh_bookmark_views();
        self.broadcast_state();
    }

    fn remove_bookmark(&mut self, url: &str) {
        let target = url.trim();
        let before = self.bookmarks.len();
        self.bookmarks.retain(|entry| entry.url != target);
        if self.bookmarks.len() != before {
            let _ = save_bookmarks(&self.config_dir, &self.bookmarks);
        }
        self.refresh_bookmark_views();
        self.broadcast_state();
    }

    fn handle_download_started(&mut self, url: String, path: String) {
        if self
            .downloads
            .iter()
            .any(|item| item.path == path && item.state == "in_progress")
        {
            return;
        }
        let target = PathBuf::from(&path);
        let filename = target
            .file_name()
            .and_then(|value| value.to_str())
            .unwrap_or("download")
            .to_string();
        let id = self.next_download_id;
        self.next_download_id += 1;
        self.downloads.insert(
            0,
            DownloadItem {
                id,
                url,
                filename,
                path,
                state: "in_progress".to_string(),
                started_at: now_unix(),
                finished_at: None,
                size_bytes: None,
            },
        );
        self.downloads.truncate(MAX_DOWNLOADS);
        if !self.private_mode {
            let _ = save_downloads(&self.config_dir, &self.downloads);
        }
        self.refresh_download_views();
        self.broadcast_state();
    }

    fn handle_download_finished(&mut self, url: String, path: Option<String>, success: bool) {
        let index = if let Some(path_str) = path.as_deref() {
            self.downloads
                .iter()
                .position(|item| item.path == path_str)
                .or_else(|| {
                    self.downloads
                        .iter()
                        .position(|item| item.url == url && item.state == "in_progress")
                })
        } else {
            self.downloads
                .iter()
                .position(|item| item.url == url && item.state == "in_progress")
        };
        let Some(index) = index else {
            return;
        };
        let reserved_key = self.downloads[index].path.clone();
        let item = &mut self.downloads[index];
        item.state = if success { "done" } else { "failed" }.to_string();
        item.finished_at = Some(now_unix());
        if let Some(path_str) = path {
            item.path = path_str;
            if let Some(name) = Path::new(&item.path)
                .file_name()
                .and_then(|value| value.to_str())
            {
                item.filename = name.to_string();
            }
        }
        if success {
            if let Ok(metadata) = fs::metadata(&item.path) {
                if metadata.is_file() {
                    item.size_bytes = Some(metadata.len());
                }
            }
        }
        let finished_path = item.path.clone();
        if let Ok(mut reserved) = self.download_reservations.lock() {
            reserved.remove(&reserved_key);
            reserved.remove(&finished_path);
        }
        if !self.private_mode {
            let _ = save_downloads(&self.config_dir, &self.downloads);
        }
        self.refresh_download_views();
        self.broadcast_state();
    }

    fn remove_download(&mut self, id: u64) {
        let before = self.downloads.len();
        self.downloads.retain(|item| item.id != id);
        if self.downloads.len() != before && !self.private_mode {
            let _ = save_downloads(&self.config_dir, &self.downloads);
        }
        self.refresh_download_views();
        self.broadcast_state();
    }

    fn clear_downloads(&mut self) {
        self.downloads.clear();
        if !self.private_mode {
            let _ = save_downloads(&self.config_dir, &self.downloads);
        }
        self.refresh_download_views();
        self.broadcast_state();
    }

    fn open_download(&self, id: u64) {
        let Some(item) = self.downloads.iter().find(|item| item.id == id) else {
            return;
        };
        if item.state != "done" {
            return;
        }
        let dir = downloads_dir();
        let _ = fs::create_dir_all(&dir);
        let Ok(canonical_dir) = fs::canonicalize(&dir) else {
            return;
        };
        let Ok(canonical_path) = fs::canonicalize(&item.path) else {
            return;
        };
        if !canonical_path.starts_with(&canonical_dir) || !canonical_path.is_file() {
            return;
        }
        open_path_with_system(&canonical_path);
    }

    fn open_downloads_folder(&self) {
        let dir = downloads_dir();
        let _ = fs::create_dir_all(&dir);
        open_path_with_system(&dir);
    }

    fn toggle_extension(&mut self, id: &str, enabled: bool, reply_tab: Option<u64>) {
        let mut changed = false;
        for extension in self.extensions.iter_mut() {
            if extension.id == id {
                extension.enabled = enabled;
                changed = true;
                break;
            }
        }
        if changed {
            let _ = save_extension_states(&self.config_dir, &self.extensions);
            self.extension_revision = self.extension_revision.wrapping_add(1);
        }
        self.refresh_extension_views(reply_tab, "Extension updated. Reload open pages to apply.");
    }

    fn reload_extensions(&mut self, reply_tab: Option<u64>) {
        self.extensions = load_extensions(&self.config_dir);
        self.extension_revision = self.extension_revision.wrapping_add(1);
        self.refresh_extension_views(reply_tab, "Extensions reloaded from folder.");
    }

    fn install_example_extension(&mut self, reply_tab: Option<u64>) {
        let notice = match install_example_extension(&self.config_dir) {
            Ok(()) => {
                self.extensions = load_extensions(&self.config_dir);
                self.extension_revision = self.extension_revision.wrapping_add(1);
                "Example extension installed. Reload open pages to see it."
            }
            Err(_) => "Could not install the example extension.",
        };
        self.refresh_extension_views(reply_tab, notice);
    }

    fn open_extensions_folder(&self) {
        let dir = extensions_dir(&self.config_dir);
        let _ = fs::create_dir_all(&dir);
        open_path_with_system(&dir);
    }

    fn reload_open_web_tabs(&mut self, context: &mut WebContext) {
        let ids: Vec<u64> = self
            .tabs
            .iter()
            .filter(|tab| is_web_url(&tab.url) && self.content_webviews.contains_key(&tab.id))
            .map(|tab| tab.id)
            .collect();
        let bounds = self.layout.content_bounds();
        let theme = self.current_theme();
        let privacy_script = privacy_init_script(&self.settings, self.private_mode);
        for id in &ids {
            let Some(stored_url) = self
                .tabs
                .iter()
                .find(|tab| tab.id == *id)
                .map(|tab| tab.url.clone())
            else {
                continue;
            };
            self.content_webviews.remove(id);
            let register_protocol = self.needs_protocol_registration();
            match build_content_webview(
                context,
                &self.platform,
                &self.window,
                &self.sender,
                &self.extensions,
                self.download_reservations.clone(),
                &theme,
                &privacy_script,
                *id,
                &stored_url,
                bounds,
                false,
                register_protocol,
            ) {
                Ok(webview) => {
                    self.mark_protocol_registered();
                    self.webview_extension_revision
                        .insert(*id, self.extension_revision);
                    self.content_webviews.insert(*id, webview);
                    if let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == *id) {
                        tab.loading = true;
                    }
                }
                Err(err) => {
                    eprintln!("lemph-browser: could not reload tab webview: {err}");
                }
            }
        }
        if let Some(active_id) = self.active_id {
            if ids.contains(&active_id) {
                if let Some(webview) = self.content_webviews.get(&active_id) {
                    let _ = webview.set_bounds(bounds);
                    let _ = webview.set_visible(true);
                    let _ = webview.focus();
                }
            }
        }
        self.broadcast_state();
    }

    fn reorder_tabs(&mut self, order: &[u64]) {
        let old = std::mem::take(&mut self.tabs);
        let mut new_tabs: Vec<TabState> = Vec::with_capacity(old.len());
        for id in order {
            if let Some(tab) = old.iter().find(|tab| tab.id == *id) {
                if !new_tabs.iter().any(|existing| existing.id == tab.id) {
                    new_tabs.push(tab.clone());
                }
            }
        }
        for tab in &old {
            if !new_tabs.iter().any(|existing| existing.id == tab.id) {
                new_tabs.push(tab.clone());
            }
        }
        self.tabs = new_tabs;
        self.persist_session();
        self.broadcast_state();
    }

    fn apply_settings_value(&mut self, raw: &Value, reply_tab: Option<u64>, context: &mut WebContext) {
        match Settings::from_json_object(raw) {
            Ok(next_settings) => {
                let sidebar_changed = next_settings.show_sidebar != self.settings.show_sidebar;
                let security_changed = next_settings.ad_blocking != self.settings.ad_blocking
                    || next_settings.tracker_blocking != self.settings.tracker_blocking
                    || next_settings.https_only != self.settings.https_only;
                self.settings = next_settings;
                let _ = save_settings(&self.config_dir, &self.settings);
                if sidebar_changed {
                    self.layout.sidebar_visible = self.settings.show_sidebar;
                    self.apply_layout();
                }
                let theme_js = format!(
                    "window.lemphSetTheme && window.lemphSetTheme({});",
                    json_string(&self.current_theme())
                );
                let internal_ids: Vec<u64> = self
                    .tabs
                    .iter()
                    .filter(|tab| internal_kind(&tab.url).is_some())
                    .map(|tab| tab.id)
                    .collect();
                for id in internal_ids {
                    self.eval_on_tab(id, &theme_js);
                }
                let site_ids: Vec<u64> = self
                    .tabs
                    .iter()
                    .filter(|tab| is_web_url(&tab.url) && is_lemph_site_url(&tab.url))
                    .map(|tab| tab.id)
                    .collect();
                let site_theme_js = lemph_page_theme_script(&self.current_theme());
                for id in site_ids {
                    self.eval_on_tab(id, &site_theme_js);
                }
                if let Some(tab_id) = reply_tab {
                    let settings_json =
                        serde_json::to_string(&self.settings).unwrap_or_else(|_| "{}".to_string());
                    let script = format!(
                        "window.lemphSettingsResult && window.lemphSettingsResult(true, {}, {}, {});",
                        json_string("Settings saved."),
                        settings_json,
                        self.history.len()
                    );
                    self.eval_on_tab(tab_id, &script);
                }
                if security_changed {
                    self.reload_open_web_tabs(context);
                } else {
                    self.broadcast_state();
                }
            }
            Err(message) => {
                if let Some(tab_id) = reply_tab {
                    let script = format!(
                        "window.lemphSettingsResult && window.lemphSettingsResult(false, {}, null, {});",
                        json_string(&message),
                        self.history.len()
                    );
                    self.eval_on_tab(tab_id, &script);
                }
            }
        }
    }

    fn clear_history(&mut self, reply_tab: Option<u64>) {
        if self.private_mode {
            if let Some(tab_id) = reply_tab {
                self.eval_on_tab(tab_id, "window.lemphSetHistory && window.lemphSetHistory([]);");
            }
            return;
        }
        self.history.clear();
        let _ = save_history(&self.config_dir, &self.history);
        if let Some(tab_id) = reply_tab {
            self.eval_on_tab(
                tab_id,
                "window.lemphSetHistory && window.lemphSetHistory([]);",
            );
        }
        self.broadcast_state();
    }

    fn remove_history(&mut self, url: &str, visited_at: Option<u64>, reply_tab: Option<u64>) {
        if self.private_mode {
            return;
        }
        self.history.retain(|entry| {
            if entry.url != url {
                return true;
            }
            if let Some(ts) = visited_at {
                entry.visited_at != ts
            } else {
                false
            }
        });
        let _ = save_history(&self.config_dir, &self.history);
        if let Some(tab_id) = reply_tab {
            let history_json =
                serde_json::to_string(&self.history).unwrap_or_else(|_| "[]".to_string());
            self.eval_on_tab(
                tab_id,
                &format!(
                    "window.lemphSetHistory && window.lemphSetHistory({});",
                    history_json
                ),
            );
        }
        self.broadcast_state();
    }

    fn handle_chrome_ipc(
        &mut self,
        surface: &str,
        body: &str,
        normal_context: &mut WebContext,
        private_context: &mut WebContext,
    ) {
        let value: Value = serde_json::from_str(body).unwrap_or(Value::Null);
        let cmd = value.get("cmd").and_then(Value::as_str).unwrap_or("");
        if cmd == "toggle_private" {
            let next = !self.private_mode;
            self.set_private_mode(next, normal_context, private_context);
            return;
        }
        let context: &mut WebContext = if self.private_mode {
            private_context
        } else {
            normal_context
        };
        match cmd {
            "chrome_ready" => {
                let target = value
                    .get("surface")
                    .and_then(Value::as_str)
                    .unwrap_or(surface);
                self.send_surface_state(target);
            }
            "new_tab" => self.new_tab(context, None),
            "select_tab" => {
                if let Some(id) = id_from_value(value.get("id")) {
                    self.activate_tab(id, context);
                }
            }
            "close_tab" => {
                if let Some(id) = id_from_value(value.get("id")) {
                    self.close_tab(id, context);
                }
            }
            "open_internal" => {
                let page = value.get("page").and_then(Value::as_str).unwrap_or("");
                self.open_internal_tab(page, context);
            }
            "toggle_sidebar" => self.toggle_sidebar(),
            "navigate" => {
                let input = value.get("input").and_then(Value::as_str).unwrap_or("");
                let target = if self.private_mode {
                    normalize_private_input(input)
                } else {
                    normalize_input(input, &self.settings.search_url)
                };
                if let Some(id) = self.active_id {
                    self.navigate_tab(id, &target, context, true);
                } else {
                    self.new_tab(context, Some(target));
                }
            }
            "back" => self.go_back(),
            "forward" => self.go_forward(),
            "reload" => {
                if let Some(id) = self.active_id {
                    self.reload_tab(id, context);
                }
            }
            "stop" => self.stop_loading(),
            "home" => self.go_home(context),
            "focus_page" => self.focus_active(),
            "focus_omnibox" => self.focus_omnibox(),
            "toggle_bookmark" => self.toggle_active_bookmark(),
            "reorder_tabs" => {
                let ids: Vec<u64> = value
                    .get("order")
                    .and_then(Value::as_array)
                    .map(|items| {
                        items
                            .iter()
                            .filter_map(|item| id_from_value(Some(item)))
                            .collect()
                    })
                    .unwrap_or_default();
                if !ids.is_empty() {
                    self.reorder_tabs(&ids);
                }
            }
            _ => {}
        }
    }

    fn handle_content_ipc(&mut self, tab_id: u64, body: &str, context: &mut WebContext) {
        if !self.tabs.iter().any(|tab| tab.id == tab_id) {
            return;
        }
        let value: Value = serde_json::from_str(body).unwrap_or(Value::Null);
        let cmd = value.get("cmd").and_then(Value::as_str).unwrap_or("");
        let internal_page = self
            .tabs
            .iter()
            .find(|tab| tab.id == tab_id)
            .map(|tab| internal_kind(&tab.url).is_some())
            .unwrap_or(false);
        if !internal_page
            && !matches!(
                cmd,
                "content_url" | "favicon" | "shortcut" | "privacy_blocked" | "password_autofill_request"
            )
        {
            return;
        }
        match cmd {
            "content_url" => {
                let raw = value.get("url").and_then(Value::as_str).unwrap_or("");
                let stored = if internal_kind(raw).is_some() {
                    friendly_url(raw)
                } else if is_web_url(raw) {
                    raw.trim().to_string()
                } else {
                    return;
                };
                let mut changed = false;
                let mut history_changed = false;
                let mut record: Option<(String, String)> = None;
                if let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == tab_id) {
                    if tab.url != stored {
                        tab.url = stored.clone();
                        changed = true;
                        if is_web_url(&stored) {
                            record = Some((stored.clone(), tab.display_title()));
                        }
                    }
                }
                if let Some((url, title)) = record {
                    if !self.private_mode {
                        history_changed = add_visit(&mut self.history, &url, &title);
                    }
                }
                if history_changed {
                    let _ = save_history(&self.config_dir, &self.history);
                }
                if changed {
                    self.persist_session();
                    self.update_window_title();
                    self.broadcast_state();
                }
            }
            "favicon" => {
                let href = value
                    .get("href")
                    .and_then(Value::as_str)
                    .unwrap_or("")
                    .trim()
                    .to_string();
                let valid = (href.starts_with("https://")
                    || href.starts_with("http://")
                    || href.starts_with("data:image/"))
                    && href.len() <= 500;
                if valid {
                    if let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == tab_id) {
                        if tab.favicon.as_deref() != Some(href.as_str()) {
                            tab.favicon = Some(href);
                            self.broadcast_state();
                        }
                    }
                }
            }
            "shortcut" => match value.get("name").and_then(Value::as_str).unwrap_or("") {
                "new_tab" => self.new_tab(context, None),
                "close_tab" => self.close_tab(tab_id, context),
                "focus_omnibox" => self.focus_omnibox(),
                "reload" => self.reload_tab(tab_id, context),
                "back" => self.go_back(),
                "forward" => self.go_forward(),
                "next_tab" => self.cycle_tab(1, context),
                "prev_tab" => self.cycle_tab(-1, context),
                _ => {}
            },
            "privacy_blocked" => {
                let count = value
                    .get("count")
                    .and_then(Value::as_u64)
                    .unwrap_or(0)
                    .min(9999);
                if let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == tab_id) {
                    if tab.blocked_count != count {
                        tab.blocked_count = count;
                        self.broadcast_state();
                    }
                }
            }
            "password_autofill_request" => {
                let tab_url = self
                    .tabs
                    .iter()
                    .find(|tab| tab.id == tab_id)
                    .map(|tab| tab.url.clone())
                    .unwrap_or_default();
                if internal_kind(&tab_url).is_some() {
                    return;
                }
                let Some(key) = origin_key(&tab_url) else {
                    return;
                };
                let matching = self
                    .passwords
                    .iter()
                    .position(|entry| origin_key(&entry.origin).as_deref() == Some(key.as_str()));
                if let Some(index) = matching {
                    let username = self.passwords[index].username.clone();
                    let password = self.passwords[index].password.clone();
                    let host = host_of(&tab_url);
                    if !confirm_password_autofill(&self.window, &host, &username) {
                        self.eval_on_tab(
                            tab_id,
                            "window.lemphAutofillStatus && window.lemphAutofillStatus(null);",
                        );
                        return;
                    }
                    self.passwords[index].last_used_at = now_unix();
                    let _ = save_passwords(&self.config_dir, &self.passwords);
                    let script = format!(
                        "window.lemphFillPassword && window.lemphFillPassword({}, {});",
                        json_string(&username),
                        json_string(&password)
                    );
                    self.eval_on_tab(tab_id, &script);
                } else {
                    self.eval_on_tab(
                        tab_id,
                        "window.lemphAutofillStatus && window.lemphAutofillStatus(false);",
                    );
                }
            }
            "get_passwords" => {
                let is_page = self
                    .tabs
                    .iter()
                    .find(|tab| tab.id == tab_id)
                    .map(|tab| internal_kind(&tab.url) == Some("passwords"))
                    .unwrap_or(false);
                if is_page {
                    self.send_passwords_to_tab(tab_id, "");
                }
            }
            "save_password" => {
                let is_page = self
                    .tabs
                    .iter()
                    .find(|tab| tab.id == tab_id)
                    .map(|tab| internal_kind(&tab.url) == Some("passwords"))
                    .unwrap_or(false);
                if !is_page {
                    return;
                }
                let entry = value.get("entry").cloned().unwrap_or(Value::Null);
                let origin_raw = entry.get("origin").and_then(Value::as_str).unwrap_or("");
                let Some(origin) = normalize_origin(origin_raw) else {
                    self.send_passwords_to_tab(tab_id, "Enter a valid site address such as https://example.com.");
                    return;
                };
                let username = entry.get("username").and_then(Value::as_str).unwrap_or("").trim().chars().take(160).collect::<String>();
                let password = entry.get("password").and_then(Value::as_str).unwrap_or("").chars().take(512).collect::<String>();
                if username.is_empty() || password.is_empty() {
                    self.send_passwords_to_tab(tab_id, "Username and password are required.");
                    return;
                }
                let site = entry.get("site").and_then(Value::as_str).unwrap_or("").trim().chars().take(120).collect::<String>();
                let notes = entry.get("notes").and_then(Value::as_str).unwrap_or("").trim().chars().take(600).collect::<String>();
                let requested_id = entry.get("id").and_then(Value::as_str).unwrap_or("").trim().to_string();
                let now = now_unix();
                let notice;
                if let Some(existing) = self.passwords.iter_mut().find(|item| item.id == requested_id && !requested_id.is_empty()) {
                    existing.origin = origin;
                    existing.site = if site.is_empty() { existing.site.clone() } else { site };
                    existing.username = username;
                    existing.password = password;
                    existing.notes = notes;
                    existing.updated_at = now;
                    notice = "Password updated.".to_string();
                } else {
                    let mut id = format!("p{}", now);
                    let mut suffix = 1;
                    while self.passwords.iter().any(|item| item.id == id) {
                        id = format!("p{}-{}", now, suffix);
                        suffix += 1;
                    }
                    self.passwords.push(PasswordEntry {
                        id,
                        origin: origin.clone(),
                        site: if site.is_empty() { host_of(&origin).chars().take(120).collect() } else { site },
                        username,
                        password,
                        notes,
                        created_at: now,
                        updated_at: now,
                        last_used_at: 0,
                    });
                    notice = "Password saved.".to_string();
                }
                let notice = match save_passwords(&self.config_dir, &self.passwords) {
                    Ok(()) => notice,
                    Err(err) => format!("Could not save password vault: {}", err),
                };
                self.send_passwords_to_tab(tab_id, &notice);
            }
            "delete_password" => {
                let is_page = self
                    .tabs
                    .iter()
                    .find(|tab| tab.id == tab_id)
                    .map(|tab| internal_kind(&tab.url) == Some("passwords"))
                    .unwrap_or(false);
                if !is_page {
                    return;
                }
                let id = value.get("id").and_then(Value::as_str).unwrap_or("");
                self.passwords.retain(|entry| entry.id != id);
                let notice = match save_passwords(&self.config_dir, &self.passwords) {
                    Ok(()) => "Password deleted.",
                    Err(_) => "Could not update password vault.",
                };
                self.send_passwords_to_tab(tab_id, notice);
            }
            "install_store_extension" => {
                let is_extensions_page = self
                    .tabs
                    .iter()
                    .find(|tab| tab.id == tab_id)
                    .map(|tab| internal_kind(&tab.url) == Some("extensions"))
                    .unwrap_or(false);
                if !is_extensions_page {
                    return;
                }
                let raw_bundle = match value.get("bundle") {
                    Some(Value::String(text)) => text.clone(),
                    Some(other) => other.to_string(),
                    None => String::new(),
                };
                let notice = match install_store_bundle(&self.config_dir, &raw_bundle) {
                    Ok(name) => {
                        self.extensions = load_extensions(&self.config_dir);
                        self.extension_revision = self.extension_revision.wrapping_add(1);
                        format!("Installed {} from the store. Reload open pages to see it.", name)
                    }
                    Err(err) => format!("Could not install extension: {}", err),
                };
                self.refresh_extension_views(Some(tab_id), &notice);
            }
            "get_start_data" => self.send_internal_data(tab_id, "start"),
            "get_settings" => self.send_internal_data(tab_id, "settings"),
            "get_history" => self.send_internal_data(tab_id, "history"),
            "search" => {
                let q = value.get("q").and_then(Value::as_str).unwrap_or("");
                let target = if q.trim().is_empty() {
                    if self.private_mode {
                        "https://lemph.stary.lol/#private=1".to_string()
                    } else {
                        LEMPH_HOME_URL.to_string()
                    }
                } else if self.private_mode {
                    private_search_url(q)
                } else {
                    normalize_input(q, &self.settings.search_url)
                };
                self.navigate_tab(tab_id, &target, context, true);
            }
            "open_url" => {
                let raw = value.get("url").and_then(Value::as_str).unwrap_or("");
                if let Some(kind) = internal_kind(raw) {
                    let page = kind;
                    if let Some(tab) = self
                        .tabs
                        .iter()
                        .find(|tab| friendly_url(&tab.url) == friendly_url(raw))
                    {
                        let id = tab.id;
                        self.activate_tab(id, context);
                    } else {
                        self.open_internal_tab(page, context);
                    }
                } else if is_web_url(raw) {
                    let target = if self.private_mode {
                        private_search_from_url(raw).unwrap_or_else(|| raw.to_string())
                    } else {
                        raw.to_string()
                    };
                    self.navigate_tab(tab_id, &target, context, true);
                } else if !raw.trim().is_empty() {
                    let target = if self.private_mode {
                        normalize_private_input(raw)
                    } else {
                        normalize_input(raw, &self.settings.search_url)
                    };
                    self.navigate_tab(tab_id, &target, context, true);
                }
            }
            "open_internal" => {
                let page = value.get("page").and_then(Value::as_str).unwrap_or("");
                self.open_internal_tab(page, context);
            }
            "new_tab" => self.new_tab(context, None),
            "save_settings" => {
                if let Some(raw_settings) = value.get("settings") {
                    let cloned = raw_settings.clone();
                    self.apply_settings_value(&cloned, Some(tab_id), context);
                }
            }
            "clear_history" => self.clear_history(Some(tab_id)),
            "remove_history" => {
                let url = value.get("url").and_then(Value::as_str).unwrap_or("");
                let visited_at = value.get("visitedAt").and_then(Value::as_u64);
                self.remove_history(url, visited_at, Some(tab_id));
            }
            "get_bookmarks" => self.send_internal_data(tab_id, "bookmarks"),
            "toggle_bookmark" => self.toggle_active_bookmark(),
            "remove_bookmark" => {
                let url = value.get("url").and_then(Value::as_str).unwrap_or("");
                self.remove_bookmark(url);
            }
            "get_downloads" => self.send_internal_data(tab_id, "downloads"),
            "remove_download" => {
                if let Some(id) = id_from_value(value.get("id")) {
                    self.remove_download(id);
                }
            }
            "clear_downloads" => self.clear_downloads(),
            "open_download" => {
                if let Some(id) = id_from_value(value.get("id")) {
                    self.open_download(id);
                }
            }
            "open_downloads_folder" => self.open_downloads_folder(),
            "get_extensions" => self.send_internal_data(tab_id, "extensions"),
            "toggle_extension" => {
                let id = value.get("id").and_then(Value::as_str).unwrap_or("");
                let enabled = value
                    .get("enabled")
                    .and_then(Value::as_bool)
                    .unwrap_or(true);
                self.toggle_extension(id, enabled, Some(tab_id));
            }
            "reload_extensions" => self.reload_extensions(Some(tab_id)),
            "install_example_extension" => self.install_example_extension(Some(tab_id)),
            "open_extensions_folder" => self.open_extensions_folder(),
            "reload_pages" => self.reload_open_web_tabs(context),
            _ => {}
        }
    }

    fn handle_title_changed(&mut self, tab_id: u64, title: String) {
        let cleaned = title.trim().to_string();
        let mut changed = false;
        let mut record: Option<(String, String)> = None;
        if let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == tab_id) {
            let effective = if internal_kind(&tab.url).is_some() {
                internal_title(&tab.url).unwrap_or("").to_string()
            } else {
                cleaned.clone()
            };
            if tab.title != effective {
                tab.title = effective.clone();
                changed = true;
            }
            if is_web_url(&tab.url) && !effective.is_empty() {
                record = Some((tab.url.clone(), effective));
            }
        }
        if let Some((url, title)) = record {
            if !self.private_mode && add_visit(&mut self.history, &url, &title) {
                let _ = save_history(&self.config_dir, &self.history);
            }
        }
        if changed {
            self.persist_session();
            self.update_window_title();
            self.broadcast_state();
        }
    }

    fn handle_page_load(&mut self, tab_id: u64, phase: LoadPhase, raw_url: &str) {
        let stored = normalize_stored_tab_url(raw_url, &self.settings);
        let is_internal = internal_kind(&stored).is_some();
        let mut record: Option<(String, String)> = None;
        let mut exists = false;
        if let Some(tab) = self.tabs.iter_mut().find(|tab| tab.id == tab_id) {
            exists = true;
            let old_internal = internal_kind(&tab.url).is_some();
            tab.url = stored.clone();
            match phase {
                LoadPhase::Started => {
                    tab.loading = true;
                    tab.blocked_count = 0;
                    if is_internal {
                        tab.favicon = None;
                        if let Some(title) = internal_title(&stored) {
                            tab.title = title.to_string();
                        }
                    } else if old_internal || tab.title.trim().is_empty() {
                        tab.title = String::new();
                    }
                }
                LoadPhase::Finished => {
                    tab.loading = false;
                    if is_internal {
                        tab.favicon = None;
                        if let Some(title) = internal_title(&stored) {
                            tab.title = title.to_string();
                        }
                    }
                    if is_web_url(&stored) {
                        record = Some((stored.clone(), tab.display_title()));
                    }
                }
            }
        }
        if !exists {
            return;
        }
        if let Some((url, title)) = record {
            if !self.private_mode && add_visit(&mut self.history, &url, &title) {
                let _ = save_history(&self.config_dir, &self.history);
            }
        }
        if !is_internal
            && matches!(phase, LoadPhase::Finished)
            && is_web_url(&stored)
            && is_lemph_site_url(&stored)
        {
            let theme_js = lemph_page_theme_script(&self.current_theme());
            self.eval_on_tab(tab_id, &theme_js);
        }
        self.persist_session();
        self.update_window_title();
        self.broadcast_state();
    }

    fn process_action(
        &mut self,
        action: Action,
        normal_context: &mut WebContext,
        private_context: &mut WebContext,
    ) {
        match action {
            Action::ChromeIpc { surface, body } => {
                self.handle_chrome_ipc(&surface, &body, normal_context, private_context)
            }
            Action::ContentIpc { tab_id, body } => {
                if self.private_mode {
                    self.handle_content_ipc(tab_id, &body, private_context)
                } else {
                    self.handle_content_ipc(tab_id, &body, normal_context)
                }
            }
            Action::TitleChanged { tab_id, title } => self.handle_title_changed(tab_id, title),
            Action::PageLoad { tab_id, phase, url } => self.handle_page_load(tab_id, phase, &url),
            Action::NewWindowRequest { tab_id, url } => {
                let stored = if url.trim().is_empty() || url.starts_with("about:") {
                    if self.private_mode {
                        NEWTAB_FRIENDLY.to_string()
                    } else {
                        self.settings.new_tab_stored_url()
                    }
                } else if is_web_url(&url) {
                    if self.private_mode {
                        private_search_from_url(&url).unwrap_or(url)
                    } else {
                        url
                    }
                } else if self.private_mode {
                    normalize_private_input(&url)
                } else {
                    normalize_input(&url, &self.settings.search_url)
                };
                let _ = tab_id;
                if self.private_mode {
                    self.new_tab(private_context, Some(stored));
                } else {
                    self.new_tab(normal_context, Some(stored));
                }
            }
            Action::DownloadStarted { url, path } => self.handle_download_started(url, path),
            Action::DownloadFinished { url, path, success } => {
                self.handle_download_finished(url, path, success)
            }
        }
    }
}

fn id_from_value(value: Option<&Value>) -> Option<u64> {
    let value = value?;
    if let Some(id) = value.as_u64() {
        return Some(id);
    }
    value.as_str().and_then(|text| text.parse::<u64>().ok())
}

fn drain_actions(
    receiver: &Receiver<Action>,
    app: &mut BrowserApp,
    normal_context: &mut WebContext,
    private_context: &mut WebContext,
) {
    while let Ok(action) = receiver.try_recv() {
        app.process_action(action, normal_context, private_context);
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|arg| arg == "--version" || arg == "-V") {
        println!("{} {}", APP_NAME, APP_VERSION);
        return;
    }
    if args.iter().any(|arg| arg == "--help" || arg == "-h") {
        println!("{APP_NAME} {APP_VERSION}");
        println!("Usage: lemph-browser [URL]");
        println!();
        println!("A lightweight desktop browser in Rust built around the Lemph search engine.");
        println!("Pass a URL to open it in a new tab on startup.");
        return;
    }
    let startup_input = args
        .into_iter()
        .find(|arg| !arg.trim().is_empty() && !arg.starts_with("--"));

    #[cfg(target_os = "linux")]
    {
        if let Err(err) = gtk::init() {
            eprintln!("lemph-browser: could not initialize GTK: {err}");
            std::process::exit(1);
        }
    }

    let event_loop = EventLoopBuilder::<UserEvent>::with_user_event().build();
    let proxy = event_loop.create_proxy();
    let (tx, rx) = mpsc::channel::<Action>();
    let sender = ActionSender { tx, proxy };

    let mut window_builder = WindowBuilder::new()
        .with_title(APP_NAME)
        .with_inner_size(TaoLogicalSize::new(INITIAL_WIDTH, INITIAL_HEIGHT))
        .with_min_inner_size(TaoLogicalSize::new(MIN_WIDTH, MIN_HEIGHT));
    if let Ok(icon) = Icon::from_rgba(ICON_RGBA.to_vec(), 32, 32) {
        window_builder = window_builder.with_window_icon(Some(icon));
    }
    let window = window_builder
        .build(&event_loop)
        .expect("failed to create the Lemph Browser window");
    let platform = create_platform(&window);

    let config_dir = config_dir();
    let data_dir = data_dir();
    let _ = std::fs::create_dir_all(&config_dir);
    let _ = std::fs::create_dir_all(&data_dir);

    let settings = load_settings(&config_dir);
    let history = load_history(&config_dir);
    let bookmarks = load_bookmarks(&config_dir);
    let downloads = load_downloads(&config_dir);
    let extensions = load_extensions(&config_dir);
    let passwords = load_passwords(&config_dir);
    let _ = fs::create_dir_all(downloads_dir());
    let next_download_id = downloads
        .iter()
        .map(|item| item.id)
        .max()
        .unwrap_or(0)
        .saturating_add(1);
    let session = load_session(&config_dir);

    let scale = window.scale_factor();
    let logical = window.inner_size().to_logical::<f64>(scale);
    let layout = Layout::new(logical.width, logical.height, settings.show_sidebar);
    let mut sidebar_context = WebContext::new(Some(data_dir.join("webview").join("sidebar")));
    let mut toolbar_context = WebContext::new(Some(data_dir.join("webview").join("toolbar")));
    let mut web_context = WebContext::new(Some(data_dir.join("webview").join("content")));
    let mut private_context = WebContext::new(Some(data_dir.join("webview").join("private")));

    let sidebar = build_chrome_webview(
        &mut sidebar_context,
        &platform,
        &window,
        &sender,
        layout.sidebar_bounds(),
        "sidebar.html",
        layout.sidebar_visible,
        "sidebar",
        true,
    )
    .expect("failed to create the Lemph Browser sidebar");
    let toolbar = build_chrome_webview(
        &mut toolbar_context,
        &platform,
        &window,
        &sender,
        layout.toolbar_bounds(),
        "toolbar.html",
        true,
        "toolbar",
        true,
    )
    .expect("failed to create the Lemph Browser toolbar");

    let mut tabs: Vec<TabState> = Vec::new();
    let mut active_id: Option<u64> = None;
    let mut next_id: u64 = 1;

    if settings.restore_session && !session.tabs.is_empty() {
        for (index, saved) in session.tabs.iter().enumerate() {
            let url = normalize_stored_tab_url(&saved.url, &settings);
            let title = if saved.title.trim().is_empty() {
                internal_title(&url)
                    .map(str::to_string)
                    .unwrap_or_else(|| fallback_title(&url))
            } else {
                saved.title.trim().to_string()
            };
            let id = next_id;
            next_id += 1;
            if index == session.active {
                active_id = Some(id);
            }
            tabs.push(TabState {
                id,
                url,
                title,
                loading: false,
                favicon: None,
                blocked_count: 0,
            });
        }
    }
    if tabs.is_empty() {
        let url = normalize_stored_tab_url(&settings.new_tab_stored_url(), &settings);
        let title = internal_title(&url)
            .map(str::to_string)
            .unwrap_or_else(|| fallback_title(&url));
        let id = next_id;
        next_id += 1;
        tabs.push(TabState {
            id,
            url,
            title,
            loading: false,
            favicon: None,
            blocked_count: 0,
        });
        active_id = Some(id);
    }
    if active_id.is_none() {
        active_id = tabs.first().map(|tab| tab.id);
    }

    let mut app = BrowserApp {
        settings,
        history,
        bookmarks,
        downloads,
        extensions,
        passwords,
        tabs,
        active_id,
        next_id,
        next_download_id,
        content_protocol_registered: false,
        extension_revision: 0,
        webview_extension_revision: HashMap::new(),
        download_reservations: Arc::new(Mutex::new(HashSet::new())),
        content_webviews: HashMap::new(),
        sidebar,
        toolbar,
        window,
        platform,
        layout,
        config_dir,
        private_mode: false,
        private_protocol_registered: false,
        private_backup: None,
        sender,
    };

    if let Some(id) = app.active_id {
        app.show_tab(id, &mut web_context, true);
    }
    if let Some(input) = startup_input {
        let target = normalize_input(&input, &app.settings.search_url);
        app.new_tab(&mut web_context, Some(target));
    }
    app.update_window_title();
    app.persist_session();

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Wait;
        match event {
            Event::NewEvents(_) | Event::UserEvent(_) => {
                drain_actions(&rx, &mut app, &mut web_context, &mut private_context);
            }
            Event::WindowEvent { event, .. } => match event {
                WindowEvent::Resized(size) => {
                    let logical = size.to_logical::<f64>(app.window.scale_factor());
                    app.on_resize(logical.width, logical.height);
                }
                WindowEvent::CloseRequested => {
                    if !app.private_mode {
                        app.persist_session();
                        let _ = save_history(&app.config_dir, &app.history);
                        let _ = save_downloads(&app.config_dir, &app.downloads);
                    }
                    let _ = save_settings(&app.config_dir, &app.settings);
                    let _ = save_bookmarks(&app.config_dir, &app.bookmarks);
                    let _ = save_extension_states(&app.config_dir, &app.extensions);
                    *control_flow = ControlFlow::Exit;
                }
                _ => {}
            },
            _ => {}
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn download_reservations_prevent_collisions() {
        let dir = std::env::temp_dir().join(format!("lemph-reserve-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        let reserved = Arc::new(Mutex::new(HashSet::new()));
        let first = reserve_download_path(&dir, "report.pdf", &reserved);
        let second = reserve_download_path(&dir, "report.pdf", &reserved);
        assert_eq!(first.file_name().unwrap(), "report.pdf");
        assert_eq!(second.file_name().unwrap(), "report (1).pdf");
        let _ = fs::remove_dir_all(&dir);
    }
}
