#!/usr/bin/env bash
# Lemph Browser setup for Linux x86_64.
# Installs into /opt/lemph-browser by default (like a system browser) or a
# folder you choose, adds a lemph-browser command, and creates a desktop launcher.
set -euo pipefail

BASE_URL="${LEMPH_SETUP_BASE_URL:-https://lemph.stary.lol}"
COMPONENTS_URL="$BASE_URL/downloads/components/linux"
DEFAULT_DIR="/opt/lemph-browser"

ASSUME_YES=0
CHOSEN_DIR=""
NO_DESKTOP=0

usage() {
  cat <<EOF
Lemph Browser setup for Linux x86_64

Usage: $0 [options]
  --dir PATH      Install into PATH (default: $DEFAULT_DIR)
  --yes, -y       Accept the default folder and skip prompts
  --no-desktop    Do not create a desktop application menu entry
  --help, -h      Show this help

The setup downloads and SHA-256 verifies the browser binary, README, and icon
from $COMPONENTS_URL, installs them into the chosen folder, adds a
lemph-browser command, and creates a desktop application menu shortcut.
The default folder is $DEFAULT_DIR (system-wide; uses sudo if needed).
Settings, history, and browser data stay in ~/.config/lemph-browser and
~/.local/share/lemph-browser.
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --dir)
      [ $# -ge 2 ] || { echo "Missing value for --dir" >&2; exit 2; }
      CHOSEN_DIR="$2"; shift 2 ;;
    --dir=*)
      CHOSEN_DIR="${1#--dir=}"; shift ;;
    --yes|-y)
      ASSUME_YES=1; shift ;;
    --no-desktop)
      NO_DESKTOP=1; shift ;;
    --help|-h)
      usage; exit 0 ;;
    *)
      echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

echo "Lemph Browser Setup (Linux x86_64)"
echo "----------------------------------"

if [ -n "$CHOSEN_DIR" ]; then
  INSTALL_DIR="$CHOSEN_DIR"
elif [ "$ASSUME_YES" = "1" ] || [ ! -t 0 ]; then
  INSTALL_DIR="$DEFAULT_DIR"
else
  printf 'Install folder [%s]: ' "$DEFAULT_DIR"
  IFS= read -r answer || answer=""
  answer="${answer#"${answer%%[![:space:]]*}"}"
  answer="${answer%"${answer##*[![:space:]]}"}"
  INSTALL_DIR="${answer:-$DEFAULT_DIR}"
fi

case "$INSTALL_DIR" in
  "~") INSTALL_DIR="$HOME" ;;
  "~/"*) INSTALL_DIR="$HOME/${INSTALL_DIR#\~/}" ;;
esac
case "$INSTALL_DIR" in
  /*) ;;
  *) INSTALL_DIR="$(pwd)/$INSTALL_DIR" ;;
esac
# Remove trailing slash unless it is the filesystem root.
if [ "$INSTALL_DIR" != "/" ]; then
  while [ "${INSTALL_DIR%/}" != "$INSTALL_DIR" ]; do INSTALL_DIR="${INSTALL_DIR%/}"; done
fi

case "$INSTALL_DIR" in
  /|/bin|/sbin|/etc|/opt|/usr|/usr/bin|/usr/local|/usr/local/bin|/var)
    echo "Error: choose a dedicated folder for Lemph Browser (for example /opt/lemph-browser)." >&2
    exit 2 ;;
esac

case "$INSTALL_DIR" in
  "$HOME"|"$HOME"/*) SYSTEM_INSTALL=0 ;;
  *) SYSTEM_INSTALL=1 ;;
esac

SUDO=""
if [ "$SYSTEM_INSTALL" = "1" ] && [ "$(id -u)" -ne 0 ]; then
  if ! command -v sudo >/dev/null 2>&1; then
    echo "Error: administrator rights are needed to install into $INSTALL_DIR, but sudo is not available." >&2
    echo "Run this setup as root or choose a folder inside your home folder with --dir." >&2
    exit 1
  fi
  SUDO="sudo"
fi

as_root() {
  if [ -n "$SUDO" ]; then "$SUDO" "$@"; else "$@"; fi
}

if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
  echo "Error: curl or wget is required to download Lemph Browser." >&2
  exit 1
fi
if ! command -v sha256sum >/dev/null 2>&1; then
  echo "Error: sha256sum is required to verify downloads." >&2
  exit 1
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/lemph-setup.XXXXXX")"
cleanup() { rm -rf "$TMP_DIR"; }
trap cleanup EXIT INT TERM

download_file() {
  local url="$1" dest="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fL --retry 3 --connect-timeout 20 --silent --show-error -o "$dest" "$url"
  else
    wget -q --tries=3 --timeout=20 -O "$dest" "$url"
  fi
}

echo "Downloading Lemph Browser files..."
download_file "$COMPONENTS_URL/manifest.txt" "$TMP_DIR/manifest.txt"
for name in lemph-browser README-Linux.txt lemph-browser.png; do
  echo "  - $name"
  download_file "$COMPONENTS_URL/$name" "$TMP_DIR/$name"
done

echo "Verifying downloads..."
if ! (cd "$TMP_DIR" && sha256sum -c manifest.txt >/dev/null); then
  echo "Error: download verification failed. Please try again." >&2
  exit 1
fi

if [ "$SYSTEM_INSTALL" = "1" ]; then
  if [ -n "$SUDO" ]; then
    echo "Installing into $INSTALL_DIR (sudo may ask for your password)..."
  else
    echo "Installing into $INSTALL_DIR..."
  fi
else
  echo "Installing into $INSTALL_DIR..."
fi
as_root mkdir -p "$INSTALL_DIR"
as_root cp "$TMP_DIR/lemph-browser" "$INSTALL_DIR/lemph-browser"
as_root chmod 755 "$INSTALL_DIR/lemph-browser"
as_root cp "$TMP_DIR/README-Linux.txt" "$INSTALL_DIR/README-Linux.txt"
as_root cp "$TMP_DIR/lemph-browser.png" "$INSTALL_DIR/lemph-browser.png"
as_root chmod 644 "$INSTALL_DIR/README-Linux.txt" "$INSTALL_DIR/lemph-browser.png"
# Older setup versions installed a portable.txt marker; setup installs now use
# the standard per-user config and data folders.
as_root rm -f "$INSTALL_DIR/portable.txt"

if [ "$SYSTEM_INSTALL" = "1" ]; then
  CMD_DIR="/usr/local/bin"
  APPS_DIR="/usr/share/applications"
else
  CMD_DIR="$HOME/.local/bin"
  APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
fi
CMD_LINK="$CMD_DIR/lemph-browser"
as_root mkdir -p "$CMD_DIR"
if [ "$CMD_LINK" != "$INSTALL_DIR/lemph-browser" ]; then
  as_root ln -sfn "$INSTALL_DIR/lemph-browser" "$CMD_LINK"
fi

DESKTOP_DEST=""
if [ "$NO_DESKTOP" != "1" ]; then
  EXEC_PATH="$INSTALL_DIR/lemph-browser"
  EXEC_ESCAPED="${EXEC_PATH//\\/\\\\}"
  EXEC_ESCAPED="${EXEC_ESCAPED//\"/\\\"}"
  ICON_PATH="$INSTALL_DIR/lemph-browser.png"
  DESKTOP_SRC="$TMP_DIR/lemph-browser.desktop"
  {
    printf '[Desktop Entry]\n'
    printf 'Type=Application\n'
    printf 'Version=1.0\n'
    printf 'Name=Lemph Browser\n'
    printf 'Comment=Built around Lemph Search\n'
    printf 'Exec="%s" %%u\n' "$EXEC_ESCAPED"
    printf 'Icon=%s\n' "$ICON_PATH"
    printf 'Terminal=false\n'
    printf 'Categories=Network;WebBrowser;\n'
    printf 'MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;\n'
    printf 'StartupWMClass=lemph-browser\n'
  } > "$DESKTOP_SRC"
  as_root mkdir -p "$APPS_DIR"
  DESKTOP_DEST="$APPS_DIR/lemph-browser.desktop"
  as_root cp "$DESKTOP_SRC" "$DESKTOP_DEST"
  as_root chmod 644 "$DESKTOP_DEST"
  if command -v update-desktop-database >/dev/null 2>&1; then
    as_root update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
  fi
  echo "Desktop shortcut: $DESKTOP_DEST"
fi

echo
echo "Lemph Browser is installed in:"
echo "  $INSTALL_DIR"
echo
echo "Run it with:"
if [ "$CMD_LINK" = "/usr/local/bin/lemph-browser" ]; then
  echo "  lemph-browser"
else
  echo "  $CMD_LINK"
fi
if [ "$NO_DESKTOP" != "1" ]; then
  echo "or launch \"Lemph Browser\" from your application menu."
fi
echo "Command: $CMD_LINK"
if [ "$NO_DESKTOP" != "1" ]; then
  echo "Desktop: $DESKTOP_DEST"
fi
echo "Config:  ~/.config/lemph-browser (created on first run)"
echo "Data:    ~/.local/share/lemph-browser"
