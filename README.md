<div align="center">

# flopaNX

**FlipCTL on Nintendo Switch running Linux**

[Full microSD image](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7) · [Install guide](image/) · [Updates](#switch-versions) · [On the console](#on-the-console) · [Verification](VERIFY.md)

<img src="media/hero.png" width="100%" alt="flopaNX on a yellow Switch with the Wi-Fi Scanner dolphin on the orange FlipCTL display">

<sub><a href="media/scanner-dolphin.png">Wi-Fi Scanner screenshot</a> from a flopaNX ARM64 simulation · <a href="https://www.nintendo.com/jp/hardware/switch/lite/">Console render by Nintendo</a></sub>

</div>

Run FlipCTL on the console, switch to a Linux desktop, write a Python app and run it back on the amber display.

## [0.8 · FlipCTL 24 and the animated aquarium](https://github.com/aifadetri/flopaNX/releases/tag/v0.8)

| Animated Desktop profile | Aquarium |
|:---:|:---:|
| ![FlipCTL 24 home screen](media/desktop24.png) | ![Aquarium on flopaNX](media/aquarium08.png) |

**Already running 0.7?** Connect to Wi-Fi, save your work and choose **+ → Updates → 0.8**. Press **A** twice. Keep Wi-Fi connected for the first 6.24 MB download. The interface restarts while Linux keeps running.

Use **+ → Aquarium** to swim with the D-pad. Press A or B to return. The scene also plays after one idle minute on the animated computer screen. Toggle it with **+ → Idle**. [How the animation works and asset credits](motion/).

## Install flopaNX

| Starting point | What to use |
|---|---|
| Fresh microSD | [Full image downloader](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7) for macOS, Windows or Linux |
| Already on 0.6 | [One-time frontend upgrade](https://github.com/aifadetri/flopaNX/releases/tag/v0.7) |
| Already on 0.7 or later | **+ → Updates → 0.8** |

For a fresh install, extract the ZIP for your computer and run the downloader. It fetches Switchroot, Hekate and flopaNX and produces **flopaNX-0.7.img** in your Downloads/flopaNX-0.7 folder. Allow 20 GB of free space. The image boots 0.7. Install 0.8 from the console after connecting to Wi-Fi. The [install guide](image/) covers verification, flashing and first boot.

> **Use a separate 16 GB or larger card.** Flashing erases the entire selected card, including emuMMC. Back it up first. Once written, start Hekate and allow autoboot or select **More Configs → flopaNX**. The console must already be able to boot Linux through Hekate.

**Model compatibility** · flopaNX targets the first-generation Nintendo Switch family. [Switchroot Linux](https://wiki.switchroot.org/wiki) supports the full family. Earlier flopaNX builds ran on the handheld-only model shown below. Boot and Joy-Con input on the original (V1), revised (V2) and OLED consoles still need testing.

## On the console

<table>
<tr>
<td width="55%"><img src="media/hardware.jpg" alt="Yellow Switch showing the Wi-Fi Scanner dolphin in FlipCTL"></td>
<td>

**Running on Nintendo Switch**

The dolphin is showing a WPS warning in Wi-Fi Scanner. This photo was taken on a real console running FlipCTL through flopaNX.

The screenshots below come from ARM64 test sessions. The desktop and Python examples were captured on 0.6.

</td>
</tr>
</table>

| Handheld controls | Linux desktop |
|:---:|:---:|
| ![Quick controls](media/controls08.png) | ![Desktop with pixel sunset](media/desktop.png) |
| **Edit a Python app** | **Run it in FlipCTL** |
| ![Python editor](media/editor.png) | ![Counter app running in FlipCTL](media/demo.png) |

## Switch versions

**First time on 0.6?** Follow the [one-time upgrade instructions](https://github.com/aifadetri/flopaNX/releases/tag/v0.7). After that, use the console itself.

1. Save your work. The panel restarts when switching versions, which can close its terminal and desktop windows.
2. Open **+ → Updates**. On FlipCTL 24 the menu path is **Settings → System → Update Flipper OS**. On 862 it is **Settings → Update FlipperOS**.
3. Choose a version with the D-pad or touchscreen. Press **A** to review, then **A** again to install. **B** cancels before installation.
4. To roll back, open the same menu and choose an older version.

| 1 · FlipCTL Settings | 2 · flopaNX version picker |
|:---:|:---:|
| ![Selected Update Flipper OS row in build 24](media/settings24.png) | ![Signed GitHub catalog](media/updates08.png) |

flopaNX recognizes the highlighted English settings row in builds 862 and 24 and opens its own full-screen picker. **Reinstall FlipperOS** is a separate command. The picker can use local copies if GitHub is unavailable.

<details>
<summary><strong>Nine compatible frontend versions</strong> · 0.1 to 0.8</summary>

| Version | Interface |
|---|---|
| 0.8 | FlipCTL 24, animated aquarium and idle controls |
| 0.7 | GitHub updates and version selector |
| 0.6 | Desktop editor and Python apps |
| 0.5 | Desktop and pointer controls |
| 0.4 | Panel and terminal responsiveness improvements |
| 0.3.1 | flopaNX branding |
| 0.3 | Terminal and controls |
| 0.2 | Device view, Wi-Fi and app catalog |
| 0.1 | Original full-screen panel |

Each version includes the update shortcut in Settings. Earlier versions may lack desktop or network controls. Switching versions keeps your apps, home directory, Wi-Fi profiles, Linux base, FlipCTL, kernel and bootloader in place.

| Offline copies | Before installation |
|:---:|:---:|
| ![Offline version picker](media/updates.png) | ![Review before installing](media/confirm.png) |

</details>

**Tested with the public feed** · On an ARM64 snapshot of the 0.7 image, the original picker downloaded 0.8 from GitHub and the new panel fetched and verified FlipCTL 24. We also tested the desktop, a Python app and an offline 0.8 → 0.7 → 0.8 round trip. Physical testing of 0.8 is pending.

## Under the hood

- [Frontend](frontend/) and [motion adapters](motion/) contain the 0.8 panel, desktop, terminal, editor and sample Python app.
- [Updater](updater/) verifies the catalog and packages, then starts the selected interface as the desktop user. The launcher checks the panel at startup. The original FlipCTL 862 remains installed for recovery.
- [Verification guide](VERIFY.md) explains the signed feed and manual checks. Release assets contain the offline copies needed by the launcher.
- [Report an issue](https://github.com/aifadetri/flopaNX/issues) with your version, the steps you took and what appeared on screen. Remove private details from screenshots.

---

Independent community project by [@aifadetri](https://github.com/aifadetri). Unaffiliated with Nintendo and Flipper Devices.
