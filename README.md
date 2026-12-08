<div align="center">
  <img src="assets/logo.png" alt="TideTab logo" width="120">

  # 🌊 TideTab

  **The living, self-cleaning web browser.**

  *Find your flow.*

  [![Download](https://img.shields.io/badge/Download-TideTab-168B91?style=for-the-badge)](https://github.com/stacksyguy/tidetab/releases)
  [![Website](https://img.shields.io/badge/Official-Website-247BA0?style=for-the-badge)](https://stacksyguy.github.io/tidetab/)
  [![Release](https://img.shields.io/github/v/release/stacksyguy/tidetab?include_prereleases&style=for-the-badge&color=168B91)](https://github.com/stacksyguy/tidetab/releases)

  [Website](https://stacksyguy.github.io/tidetab/) · [Downloads](https://github.com/stacksyguy/tidetab/releases) · [Report a bug](https://github.com/stacksyguy/tidetab/issues) · [Privacy](https://stacksyguy.github.io/tidetab/privacy.html)
</div>

---

## What is TideTab?

TideTab is an independent, ocean-inspired desktop web browser designed to make browsing feel calmer, more organized and more personal. Instead of letting unused tabs pile up, TideTab helps you manage your browsing space through living tabs, automatic archiving and intuitive organization tools.

Built with Python and Qt WebEngine, TideTab combines a familiar browser interface with its own approach to tab management, customization and accessibility.

## Features

### 🌊 A living browsing experience
- Living tabs and automatic tab archiving.
- Drifted Shelf and Canvas Stream.
- Smooth scrolling and animated tab groups.

### 🗂️ Stay organized
- Chrome-inspired colored tab groups.
- Save, close and reopen groups from the bookmarks bar.
- Nested bookmark folders and bookmark manager.
- Add bookmarks directly using URLs, or import and export HTML bookmarks.

### 🎨 Make it yours
- Ocean-inspired interface, customizable homepage and themes.
- Accessibility options and dyslexia-friendly fonts.
- Local browsing profiles and private browsing.

### ☁️ Stay connected
- Optional Google sign-in and experimental cloud sync.
- Access tabs from other devices.
- Optional sync setup during the welcome wizard.
- Account deletion controls.

### 🔄 Stay up to date
- Automatic and manual GitHub release checks, including pre-releases.
- Choose when to install and restart.
- SHA-256 verification for supported update packages.
- Rollback protection for application file replacement errors.

## Download TideTab

Visit the [Releases page](https://github.com/stacksyguy/tidetab/releases) for the newest published builds, release notes and available checksums.

| Platform | Development status | Installation |
| --- | --- | --- |
| Windows | Public beta; installer fixes in development | Run the published Windows setup EXE, or follow the installer kit instructions. |
| Linux | Public beta | Extract the Linux ZIP and run `sh install.sh`. |
| macOS | Experimental | Extract the ZIP and follow its included README. |

> [!IMPORTANT]
> TideTab is pre-release software. Back up important browsing data before upgrading. The Windows installer has known setup issues; a hotfix is in development. macOS support is experimental. Installers may be unsigned.

### Verify your download

Compare the SHA-256 hash of your downloaded file with the matching entry in the release's `SHA256SUMS.txt`, when provided.

**Windows (PowerShell)**

```powershell
Get-FileHash .\TideTab-Setup.exe -Algorithm SHA256
```

**Linux**

```bash
sha256sum <downloaded-file>
```

**macOS**

```bash
shasum -a 256 <downloaded-file>
```

Replace the example filename with your actual download. A matching checksum verifies file integrity, not publisher identity.

## Privacy and cloud sync

Cloud sync is optional and experimental. It is not end-to-end encrypted. Passwords, cookies and saved closed tab groups are not synchronized. Review the [privacy overview](https://stacksyguy.github.io/tidetab/privacy.html) before enabling connected features.

## Development and feedback

TideTab is actively evolving. Feedback, bug reports and feature suggestions are welcome through [GitHub Issues](https://github.com/stacksyguy/tidetab/issues).

When reporting a bug, include your operating system, TideTab version, steps to reproduce, expected behavior and relevant error logs or screenshots. Remove any personal information from logs before sharing.

This repository also hosts the official TideTab website using GitHub Pages. Application downloads and platform packages are distributed through GitHub Releases.

## Project links

- [Official website](https://stacksyguy.github.io/tidetab/)
- [Releases and changelogs](https://github.com/stacksyguy/tidetab/releases)
- [Issues and suggestions](https://github.com/stacksyguy/tidetab/issues)
- [Privacy overview](https://stacksyguy.github.io/tidetab/privacy.html)

---

<div align="center">

**A little less clutter. A little more flow.**

Made by [stacksyguy](https://github.com/stacksyguy).

🌊 **Find your flow.**

</div>
