#!/bin/sh
set -eu
[ "$(id -u)" != 0 ] || { echo 'Run as your normal user.'; exit 1; }
data="${XDG_DATA_HOME:-$HOME/.local/share}"
case "$data" in /*) ;; *) data="$HOME/.local/share";; esac
rm -f "$HOME/.local/bin/tidetab" "$data/applications/tidetab.desktop" "$data/icons/hicolor/256x256/apps/tidetab.png"
rm -rf "$HOME/.local/lib/tidetab"
echo 'TideTab application removed. Browsing data and keyring entries preserved.'
