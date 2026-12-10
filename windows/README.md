# v0.52.0-dev.3 — Chrome feature batch 2
- Nonmodal find bar: Ctrl+F, live match count, Enter/Shift+Enter, Escape.
- Ctrl+Tab / Ctrl+Shift+Tab, Ctrl+PageDown / Ctrl+PageUp, Ctrl+1–8 / Ctrl+9 (last visible tab). Collapsed groups and closing tabs skipped.
- Unit tests: python -m unittest discover -s tests

# v0.52.0-dev.3 — Chrome feature batch 1

- Search open tabs (Ctrl+Shift+A, Workspace menu). Includes collapsed groups.
- Bookmark all tabs (Ctrl+Shift+D, Library menu). Saves unique HTTP(S) pages into a new folder; unavailable in private mode.
- Google Sans Text removed from optional font downloads and picker.

# TideTab v0.51.1-dev.5 — Windows installer kit

Close TideTab. Compile `TideTab.iss` with Inno Setup 6.7.1 and run `Output\TideTab-Setup.exe`. Internet required. Run `check-installer.ps1` in Windows PowerShell 5.1 before compilation to check script parsing.

Setup offers a desktop shortcut (checked by default) and optional fonts (unchecked by default). Start menu shortcut is always created. Unchecking options does not delete existing shortcuts or fonts. Six font families remain: Google Sans, Inter, Roboto, Lexend, Atkinson Hyperlegible, OpenDyslexic. Google Sans Text is no longer offered or downloaded. Existing profile files are not deleted. Optional font failures are logged and shown as a warning, not a fatal installation failure.

Python 3.12 x64 is detected or bootstrapped using the official Authenticode-verified 3.12.10 binary installer. Dependencies and launcher files are checked before success. Core setup errors stop Inno completion. Logs: `%LOCALAPPDATA%\TideTab\logs\install.log`, `startup.log` in the same folder, and `%LOCALAPPDATA%\TideTab\font-install.log`.

Direct script use: `powershell.exe -NoProfile -File .\install-windows.ps1 -DesktopShortcut -OptionalFonts` (omit either switch to skip). Native Windows parsing, compilation and clean-machine installation are not verified here. Test both checkbox states on a fresh Windows machine and with an existing profile before publishing. Install the compiled EXE manually for this installer fix.

Dev.5: normal Inno file installation, visible PowerShell, explicit exit code and fresh success marker verification. Wine is not a supported substitute for native Windows PowerShell.

- Search Tabs popup polished with a compact two-line results layout.
