Lemph Browser 1.4.1 for Windows (64-bit)
=========================================

Run lemph-browser.exe. Keep WebView2Loader.dll in the same folder.

If you used the Lemph Browser setup file, it installs the browser exe,
WebView2 loader, README, and icon into Program Files\Lemph Browser (or a
folder you choose) and creates Desktop and Start Menu shortcuts.

Requirements
- Windows 10 or Windows 11 (64-bit)
- Microsoft Edge WebView2 Runtime (preinstalled on Windows 10/11; if missing,
  install the Evergreen Runtime from Microsoft)
- Internet connection for web pages and Lemph Search

The app is unsigned, so Windows SmartScreen may show a warning:
"More info" -> "Run anyway".

Default search engine: Lemph (https://lemph.stary.lol)
Change it in Settings if you prefer Google, DuckDuckGo, Brave Search, or
Firefox (Google).

Config/data
- Setup installs store settings, history, session, bookmarks, downloads,
  extensions, and WebView data in your user profile:
  %APPDATA%\LemphBrowser and %LOCALAPPDATA%\LemphBrowser.
- Portable mode: place a portable.txt file next to lemph-browser.exe to keep
  config\ and data\ next to the executable instead (for the portable ZIP or
  direct copies).
- File downloads default to your Windows Downloads folder unless you set
  LEMPH_BROWSER_DOWNLOADS_DIR.

Uninstall
Use "Uninstall Lemph Browser" from the Start Menu folder, or run uninstall.exe
in the install folder.
