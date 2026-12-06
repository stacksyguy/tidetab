#!/bin/sh
set -eu
[ "$(id -u)" != 0 ] || { echo 'Run as your normal user, not root.'; exit 1; }
cd "$(dirname "$0")"
source_dir=$(pwd -P)
python_bin=$(command -v python3 || command -v python || true)
if [ -z "$python_bin" ] || ! "$python_bin" -c 'from PyQt6.QtWebEngineWidgets import QWebEngineView; from PyQt6.QtWidgets import QApplication' 2>/dev/null; then
    echo 'Python 3 with PyQt6 and Qt WebEngine is required.'
    if command -v pacman >/dev/null; then echo 'sudo pacman -S --needed python python-pyqt6 python-pyqt6-webengine libsecret';
    elif command -v apt-get >/dev/null; then echo 'sudo apt install python3-pyqt6 python3-pyqt6.qtwebengine libsecret-tools';
    elif command -v dnf >/dev/null; then echo 'sudo dnf install python3-qt6 python3-qt6-webengine libsecret';
    elif command -v zypper >/dev/null; then echo 'Install Python 3, PyQt6, PyQt6 WebEngine and secret-tool using your distribution packages.';
    fi
    exit 1
fi
# Separate application files from browser data; use a fixed user-local executable.
app="$HOME/.local/lib/tidetab"
bin="$HOME/.local/bin"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
case "$data" in /*) ;; *) data="$HOME/.local/share";; esac
[ "$source_dir" != "$app" ] || { echo 'Run the installer from the extracted archive.'; exit 1; }
mkdir -p "$app/assets" "$bin" "$data/applications" "$data/icons/hicolor/256x256/apps"
cp "$source_dir"/*.py "$source_dir"/README.md "$source_dir"/uninstall.sh "$app/"
cp "$source_dir"/assets/*.png "$app/assets/"
cp "$source_dir/assets/tidetab-app.png" "$data/icons/hicolor/256x256/apps/tidetab.png"
ln -sfn "$python_bin" "$app/python-runtime"
cat > "$bin/tidetab" <<'LAUNCH'
#!/bin/sh
cd "$HOME/.local/lib/tidetab" || exit 1
exec ./python-runtime main.py "$@"
LAUNCH
chmod +x "$bin/tidetab"
# Desktop Exec quoting is not shell quoting. Escape special characters for the desktop format.
"$python_bin" - "$bin/tidetab" "$data/applications/tidetab.desktop" <<'PY'
import sys
from pathlib import Path
exe = sys.argv[1]
exe = ''.join('\\\\' + c if c in '\\"`$' else '%%' if c == '%' else c for c in exe)
Path(sys.argv[2]).write_text('[Desktop Entry]\nType=Application\nName=TideTab\nComment=Browse the web\nExec=env -u QT_QUICK_BACKEND -u QSG_RENDER_LOOP QT_QPA_PLATFORMTHEME=xdgdesktopportal "'+exe+'"\nIcon=tidetab\nStartupWMClass=TideTab\nTerminal=false\nCategories=Network;WebBrowser;\nStartupNotify=true\n')
PY
command -v secret-tool >/dev/null || echo 'Optional: install secret-tool and enable a desktop keyring for remembered accounts.'
echo "Installed TideTab. Launch from your application menu or $bin/tidetab"
