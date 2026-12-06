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
