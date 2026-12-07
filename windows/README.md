# TideTab 0.50.2 — release candidate

Extract, run build-installer.bat with Inno Setup 7 installed, then run output/TideTab-Setup.exe. This kit is not a compiled installer.

Welcome and wave test controls removed; version labels unified. Existing profile paths retained. Static checks only; retest before distribution. Public account signup is not cleared for release: verify email ownership, recovery, rate limits and backend policies. Installer is unsigned. Keep Qt WebEngine updated.

## Previous documentation (historical)
# TideTab 0.48.5 Windows installer build kit
Install Inno Setup 7 (6 is also supported) from https://jrsoftware.org/isdl.php on Windows. Extract this ZIP, run build-installer.bat, or open TideTab.iss and press F9. The result is output/TideTab-Setup.exe. Distribute that EXE, not this source kit.

Setup is per-user, defaults to LocalAppData/Programs/TideTab, and offers Python 3.12 x64 installation through WinGet if needed. Internet is required for dependencies and optional fonts. The dependency installation displays a console. Profile data in LocalAppData/TideTab is retained by uninstall; Python and user fonts are also retained. The installer is unsigned. Compilation and Windows runtime are not yet tested.

The build script searches version 7 first, then version 6, then PATH. For a custom installation, pass the full ISCC.exe path as the first argument. Inno Setup 7 compilation has not yet been tested.

Recovery patch: restores native Windows title bar, removes custom nativeEvent override and hides the extra browser close button on Windows. Homepage and dependency setup fixes retained. Windows runtime and installer compilation remain untested for this patch.

## 0.48.6
Home shortcuts and recent sites display cached favicons from visited pages. Unvisited sites retain letter icons. No third-party favicon service is contacted. Open a new tab after visiting a site to see its icon. Private profiles use temporary storage.

## 0.48.7
Optional fonts run explicitly after dependency setup, before launch. Failed downloads are reported and logged to %LOCALAPPDATA%/TideTab/font-install.log. Retry with install-fonts-windows.bat in the installed application directory, then restart TideTab. Windows runtime and Inno compilation not tested.

## 0.48.8
Windows Home uses locally downloaded interface fonts via embedded CSS font faces and follows interface size. Existing Home tabs reload on settings save. No font binaries are distributed.

## 0.48.9
Reading font takes priority on Home and Reader; website reading CSS includes locally installed Windows font data. Sites with restrictive content security policies may block embedded fonts. Browser chrome retains the interface font.

## 0.50.2 security update
Ports Linux account security and deletion changes. Close all other TideTab instances before removing a profile. Test with a disposable account. Account deletion requires the deployed delete-account Edge Function and fresh authentication. Local data on other devices is not erased. Platform runtime and installer compilation are untested.


## v0.51.0-dev.1
Experimental native Chromium smooth scrolling enabled. Tab groups and bookmark folders are not yet implemented.


## v0.51.0-dev.4 — development build

- Smooth scrolling from dev.1 is unchanged.
- Right-click any unpinned tab → Add tab to group → New group. Name/color choices and group membership survive a restart. Click the colored group chip beneath the tab strip to collapse or expand; right-click it to edit, add a tab or ungroup. Drag across visible tabs to move between groups. Pinned tabs are separate. Drifted Shelf retains group information.
- Library → Bookmark manager (Ctrl+Shift+O): nested folders, edit/move/delete, drag into folders, search, Netscape HTML import/export. Existing flat folders migrate automatically; deleting folders moves their bookmarks to the parent. Ctrl+Shift+B toggles the bookmark bar.
- Menu → Cloud sync: sign in and opt in, select collections. Sync attempts every 30 seconds while running. Shared collections use revision-checked writes; if both sides changed or a new device has different data, choose a collection replacement explicitly. A local recovery copy is written before each pull. No automatic item-level merge. History is opt-in separately.
- Library → Tabs from other devices opens a copy of a remote session including groups. It does not replace your active tabs. Device snapshots persist in the cloud after disabling sync; deleting the account cascades to its sync rows.
- Cloud sync uses the existing public.tidetab_sync table and Supabase user session. No service-role key. No password, cookie, local file or wallpaper upload; data is not end-to-end encrypted. URLs can contain private information.
- Development build: back up your local profile before testing. No live Supabase or native GUI test was performed by the packager.

## dev.3 — Bookmarks bar
Visible by default, including on first upgrade. Ctrl+Shift+B toggles it. Bookmark clicks open in the current tab; All bookmarks opens the complete folder menu and manager.

## dev.4 — Chrome-inspired browser chrome

Inline colored group labels replace the separate group toolbar. The bookmarks bar uses compact favicon and folder buttons, nested menus, and responsive overflow via All bookmarks. Existing profile and sync formats are unchanged.

## v0.51.0-dev.5 — smooth tab group transitions

Group tabs ease in and out over 240 ms, with fading content and a stable inline label. The existing Smooth animations preference disables the transition.

## v0.51.0-dev.7 — saved tab groups
Right-click a group label and choose Close group to save its URLs locally and close its tabs. Click the colored bookmark-bar chip to reopen it. Right-click the chip to remove the saved copy without closing open tabs. Saved groups are per local profile; they are not cloud-synced in this build. The bookmark bar uses the address field background color.

## v0.51.0-dev.8
Add bookmarks manually by URL from the bookmarks bar context menu, All bookmarks menu, or bookmark manager. Choose a title and destination folder; HTML import remains optional.
