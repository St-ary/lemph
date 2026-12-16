Lemph Browser 1.4.1 for Linux (x86_64)
======================================

Files in this folder:
  lemph-browser          native browser executable
  lemph-browser.png      app icon
  README-Linux.txt       this file

The setup script installs these files into /opt/lemph-browser by default
(or a folder you choose), adds /usr/local/bin/lemph-browser, and creates a
desktop application menu entry at
/usr/share/applications/lemph-browser.desktop.

Run:
  lemph-browser
or launch "Lemph Browser" from your desktop application menu.

Requirements
- x86_64 Linux desktop with GTK 3 and WebKitGTK 4.1
  Debian/Ubuntu: sudo apt install libgtk-3-0 libwebkit2gtk-4.1-0
  Fedora:        sudo dnf install gtk3 webkit2gtk4.1
- Internet connection for web pages and Lemph Search

Default search engine: Lemph (https://lemph.stary.lol)
Change it in Settings if you prefer Google, DuckDuckGo, Brave Search, or
Firefox (Google).

Config/data
- Setup installs keep settings, history, session, bookmarks, downloads,
  extensions, and WebKit data in standard XDG folders:
  ~/.config/lemph-browser and ~/.local/share/lemph-browser.
- Portable mode: place a portable.txt file next to lemph-browser to keep
  config/ and data/ next to the executable instead. You can also set
  LEMPH_BROWSER_CONFIG_DIR, LEMPH_BROWSER_DATA_DIR, or
  LEMPH_BROWSER_DOWNLOADS_DIR.
- File downloads default to your user Downloads folder.

Uninstall
If installed by the setup script: sudo rm -rf /opt/lemph-browser
/usr/local/bin/lemph-browser /usr/share/applications/lemph-browser.desktop.
For a custom or per-user install, remove that folder, its lemph-browser
symlink, and its .desktop launcher.
