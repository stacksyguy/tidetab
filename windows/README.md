# v0.52.0-dev.12 — Home search and session tools

- Live search suggestions on TideTab Home using the same search provider and privacy setting as the address bar. Local suggestions remain available offline; private mode never sends partial queries. Use arrow keys, Enter, Escape or click.
- Library → Recently closed tabs lists up to 30 manually closed web tabs in the current browsing session. Reopen retains pin/group information where available. Automatically archived tabs and saved closed groups remain in their own shelves. Clearing browsing history also clears the recent list.
- Session snapshots are saved shortly after tab creation, selection, movement and URL changes. Startup restoration tracks the active view even when tabs move during group/pin restoration. This restores URLs and tab metadata, not unsaved form contents or full navigation history.
- Existing Windows installer and EXE update handling retained.
- Run logic tests: python -m unittest discover -s tests. Native GUI testing remains required.

# v0.52.0-dev.4 — Search suggestions, site controls and EXE updates

- Online suggestions from supported search engines, mixed with bookmark/history matches. Settings → Search & home → Online search suggestions. Partial search text is sent to the selected provider when enabled; private windows and custom engines use local matches only. Provider endpoints may change or be unavailable.
- Per-host zoom memory, including reset to 100%.
- Per-origin camera, microphone, location and notification permission choices in Menu → Site permissions and Site information. Changes apply to future requests; reload or stop existing media streams as needed. Existing Chromium permission decisions are no longer used implicitly.
- Windows updater recognizes verified TideTab-Setup.exe and supports ZIP fallback. Install this release manually if the previous Windows updater cannot recognize the EXE. EXE update failures are reported; the installer does not guarantee rollback of all application/runtime changes.
- Windows installer retains optional desktop and font tasks.
- Tests: python -m unittest discover -s tests. GUI, live search provider and native EXE installation require runtime verification.

# v0.52.0-dev.4 — Chrome feature batch 2
- Nonmodal find bar: Ctrl+F, live match count, Enter/Shift+Enter, Escape.
- Ctrl+Tab / Ctrl+Shift+Tab, Ctrl+PageDown / Ctrl+PageUp, Ctrl+1–8 / Ctrl+9 (last visible tab). Collapsed groups and closing tabs skipped.
- Unit tests: python -m unittest discover -s tests

# v0.52.0-dev.4 — Chrome feature batch 1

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

## dev.6 desktop tools
- F11 browser fullscreen, website fullscreen, top-edge controls.
- Ctrl+P print preview, PDF export, native printing.
- Temporary download tabs close after acceptance while their underlying view stays alive until the download finishes. Popup self-close and explicit Google website sign-in cleanup are supported conservatively. System-browser OAuth tabs cannot be closed by TideTab.

## dev.7
- Compact scrollable toolbar menus.
- Verified native TLS trust where truststore is installed, otherwise default SSL trust plus certifi when available. Windows/macOS installers provision these packages. Linux users may install distribution truststore/certifi packages; existing system trust remains supported.
- Password manager and explicit Fill saved login actions in the main menu, for the current HTTPS site only. One login per origin/profile, OS keyring required, no private mode, no cloud sync, no automatic capture or submission. Linux requires secret-tool and an unlocked keyring.
- Install manually to provision new TLS dependencies; old updater cannot repair its own failed connection.

## TideLens experimental
Open Menu → TideLens settings, choose Gemini and enter your own API key, or choose Ollama and run a local vision model (e.g. `ollama pull qwen3-vl:2b`). Click TideLens in the toolbar, drag over the page, review the crop and approve each request. No key or screenshot is written to browser settings. Private windows disable TideLens. Free-tier availability depends on your provider project.

Saved passwords: Menu → Saved passwords lists indexed origins for this profile and permits editing/deletion. Older logins are indexed when opened in Password manager. Automatic login capture is not enabled.

- TideLens: in-page selector and resizable right-side panel, formatted responses, explicit send consent.

## dev.11 hotfix
- Fix TideLens selection overlay rounded rectangle painter arguments.
- Add regression check for both rounded rectangle overloads.

## dev.11 hotfix
- Fix TideLens selection overlay rounded rectangle painter arguments.
- Add regression check for both rounded rectangle overloads.

## dev.12
- Multiple accounts per HTTPS origin with explicit selection and secure vault migration.
- TideLens related web search: AI-generated search terms, reviewed before opening Google Search. Not reverse image matching.
- Automatic password capture is not enabled.
