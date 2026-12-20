<div align="center">

# flopaNX

**FlipCTL on Nintendo Switch running Linux**

[Full microSD image](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7) · [Install guide](image/) · [Updates](#switch-versions) · [On the console](#on-the-console) · [Verification](VERIFY.md)

<img src="media/hero.png" width="100%" alt="flopaNX on a yellow Switch with the Wi-Fi Scanner dolphin on the orange FlipCTL display">

<sub><a href="media/scanner-dolphin.png">Wi-Fi Scanner screenshot</a> from a flopaNX ARM64 simulation · <a href="https://www.nintendo.com/jp/hardware/switch/lite/">Console render by Nintendo</a></sub>

</div>

Use the D-pad to explore FlipCTL, switch to a Linux desktop, write a Python app, and run it back on the orange display. **flopaNX 0.7** adds a signed GitHub update feed. You can try an earlier interface and return to the latest one without rebooting Linux.

## Get flopaNX 0.7

| Starting point | What to use |
|---|---|
| Fresh microSD | [Full image downloader](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7) for macOS, Windows or Linux |
| Already on 0.6 | [One-time frontend upgrade](https://github.com/aifadetri/flopaNX/releases/tag/v0.7) |
| Already on 0.7 | **Settings → Update FlipperOS** in FlipCTL |

For a fresh install, extract the ZIP for your computer and run the downloader. It fetches Switchroot, Hekate and flopaNX and produces **flopaNX-0.7.img** in your Downloads/flopaNX-0.7 folder. Allow 20 GB of free space. The [install guide](image/) covers verification, flashing and first boot.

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
| ![Quick controls](media/controls.png) | ![Desktop with pixel sunset](media/desktop.png) |
| **Edit a Python app** | **Run it in FlipCTL** |
| ![Python editor](media/editor.png) | ![Counter app running in FlipCTL](media/demo.png) |

## Switch versions

**First time on 0.6?** Follow the [one-time upgrade instructions](https://github.com/aifadetri/flopaNX/releases/tag/v0.7). After that, use the console itself.

1. Save your work. The panel restarts when switching versions, which can close its terminal and desktop windows.
2. Open **Settings → Update FlipperOS** in the English FlipCTL menu. On 0.7 you can also use **+ → Updates**.
3. Choose a version with the D-pad or touchscreen. Press **A** to review, then **A** again to install. **B** cancels before installation.
4. To roll back, open the same menu and choose an older version.

| 1 · FlipCTL Settings | 2 · flopaNX version picker |
|:---:|:---:|
| ![Selected Update FlipperOS row](media/settings.png) | ![Signed GitHub catalog](media/github.png) |

flopaNX recognizes the highlighted settings row in build 862 and opens its own full-screen picker. **Reinstall FlipperOS** is a separate command. The picker can use local copies if GitHub is unavailable.

<details>
<summary><strong>Eight compatible frontend versions</strong> · 0.1 to 0.7</summary>

| Version | Interface |
|---|---|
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

**Tested with the public feed** · On an ARM64 snapshot, the picker downloaded 0.6 from GitHub and returned to 0.7 in the same Linux session. Hardware testing of this update is still pending.

## Under the hood

- [Frontend](frontend/) contains the 0.7 panel, desktop, terminal, editor and sample Python app.
- [Updater](updater/) verifies the catalog and packages, then starts the selected interface as the desktop user. The launcher waits for the first rendered FlipCTL frame before accepting the change.
- [Verification guide](VERIFY.md) explains the signed feed and manual checks. Release assets contain the offline copies needed by the launcher.
- [Report an issue](https://github.com/aifadetri/flopaNX/issues) with your version, the steps you took and what appeared on screen. Remove private details from screenshots.

---

Independent community project by [@aifadetri](https://github.com/aifadetri). Unaffiliated with Nintendo and Flipper Devices.
