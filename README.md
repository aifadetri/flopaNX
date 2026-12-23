<div align="center">

# flopaNX

**FlipCTL on Nintendo Switch running Linux**

[Full microSD image](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7) · [Install guide](image/) · [Updates](#switch-versions) · [On the console](#on-the-console) · [Verification](VERIFY.md)

<img src="media/hero.png" width="100%" alt="flopaNX on a yellow Switch with the Wi-Fi Scanner dolphin on the orange FlipCTL display">

<sub><a href="media/scanner-dolphin.png">Wi-Fi Scanner screenshot</a> from a flopaNX ARM64 simulation · <a href="https://www.nintendo.com/jp/hardware/switch/lite/">Console render by Nintendo</a></sub>

</div>

Run FlipCTL on the console, switch to a Linux desktop, write a Python app and run it back on the amber display.

## Wi-Fi Monitor · 0.17

Install [0.17](https://github.com/aifadetri/flopaNX/releases/tag/v0.17) in **+ → Updates**. Press **+ → Wi-Fi → X** or tap **Monitor**. Use **Y** to open Terminal and **B** to go back.

The panel displays the wireless interface, the link signal when available and the Linux receive counter. The graph shows packets per second, scaled to the highest recent sample. A change of interface or a counter reset starts a new graph. The link signal belongs to the Wi-Fi connection. A dash means no reading is available.

<img src="media/monitor17.png" width="720" alt="Wi-Fi Monitor showing diagnostics, link signal, received packet count and receive rate">

<sub>Panel rendering with sample values.</sub>

**Stock systems show Diagnostics only.** The public update runs as the desktop user. It neither installs a driver nor enables monitor mode. The diagnostics screen reads local Linux counters and does not save packets or network names.

On consoles separately provisioned with a compatible owner helper and receive-only driver, the panel can request a temporary session for the configured access point. The helper and device-specific module are outside the public release. The user must confirm the interruption of Wi-Fi and SSH, then authorize the request at the Linux prompt. **A** requests an early return to Wi-Fi. Closing the screen leaves the helper's timer running. Restart flopaSSH after Wi-Fi reconnects. Switching panel versions leaves the owner components in place.

## SSH and SFTP · 0.16

Install [0.16](https://github.com/aifadetri/flopaNX/releases/tag/v0.16) or later in **+ → Updates**. Install [flopaSSH](https://aifadetri.github.io/FlopaStore/apps/flopassh/) in **FlopaStore → Browse → Switch only**. The panel includes the OpenSSH server and upgrades unmodified FlopaStore 0.1.0 and 0.2.0 clients to 0.3.0.

1. On the same trusted Wi-Fi, transfer your laptop’s Ed25519 **public .pub file** to the flopaDrop Inbox. Keep the private key on your computer.
2. Open **Apps → Network → flopaSSH**. Use **A** on Server. Match the fingerprint against `ssh-keygen -lf ~/.ssh/id_ed25519.pub` on your laptop before pressing **X**. This approves full access as the Ubuntu user flopa.
3. Use the SSH command on the screen. **Right → A** shows the QR code and host fingerprint. Verify both lines of the fingerprint before accepting on your laptop. See the [SSH and SFTP guide](https://github.com/aifadetri/FlopaStore/tree/main/apps/flopassh).
4. **B** leaves the service running for the rest of the timer. Stop with **A** twice on Server or tap **SSH ON** in **+** to open the connection card and choose **Stop SSH**.

| Approve one laptop key | Connect from the same Wi-Fi |
|:---:|:---:|
| ![Review the client fingerprint](media/review16.png) | ![Connection details and host key](media/ssh16.png) |

These are ARM64 simulation screenshots. Use the IP and fingerprints on your own console. The default is off. Each session lasts 15, 30 or 60 minutes and allows a single key on the selected Wi-Fi subnet. No owner setup is needed. The service runs with desktop user permissions and does not change system SSH settings.

## Terminal admin · 0.15

Install [0.15](https://github.com/aifadetri/flopaNX/releases/tag/v0.15) from **+ → Updates**. Open **+ → Terminal → Admin** to see the host account status. After enrollment, **Check sudo** verifies the password and **Change password** opens the Ubuntu password prompt in a separate terminal. Input stays hidden. Your original shell remains open.

**First use on a stock card requires one visit to a Mac.** The OTA runs as the desktop user and cannot grant itself administrator access. The optional [Mac owner utility](https://github.com/aifadetri/flopaNX/releases/download/v0.15/flopaNX-Owner-Mac.zip) sets a password of your choice and enrolls `flopa` in the sudo group at the next boot. It preserves the image, apps and user files. Automatic login stays on. Follow the [setup and safety guide](owner/) before enabling it. An OTA rollback leaves the account settings intact.

| First use | Enrolled account |
|:---:|:---:|
| ![Owner setup instructions in Terminal](media/setup15.png) | ![Check sudo or change password](media/admin15.png) |

Both screenshots come from ARM64 test systems. Physical Switch verification is pending.

## External Display

[**0.14 · Release and update instructions**](https://github.com/aifadetri/flopaNX/releases/tag/v0.14)

Save your work and choose **+ → Updates → 0.14**. Press **Y** to refresh, **A** to review and **A** again to install. The panel restarts and closes open terminal and desktop sessions. Linux stays running.

| Switch · Choose a display | Browser · Separate Linux desktop |
|:---:|:---:|
| ![On Switch and External Display](media/choose14.png) | ![Browser with the Openbox desktop](media/external14.png) |

1. Connect the console and computer to the same trusted Wi-Fi network. Open **+ → X → Desktop → External Display** or use Desktop Computer in FlipCTL. Select **On Switch** for the original local desktop.
2. Scan the QR code or type the console's HTTPS address, including **8443**, in your browser. The console makes a temporary certificate. Compare its SHA-256 fingerprint in the browser's certificate viewer with the two lines below the address. Stop if they differ or you cannot verify it.
3. Click **Connect to Switch**. Check that the six digits match on both screens before pressing **A** to allow access. Press **B** to deny. Only approve your own browser. It will have full access to your Linux user account.
4. Use the mouse and keyboard on the browser desktop while the console runs FlipCTL. Click the desktop for keyboard focus. Use **Keys** for shortcuts intercepted by the browser.
5. Save your work before ending the session. Use **End session** in the browser or **+ → X → Desktop → Stop display** on the console.

| FlipCTL stays available | Terminal in the browser |
|:---:|:---:|
| ![FlipCTL menu on the handheld during a session](media/flipctl14.png) | ![Linux terminal in Chrome](media/terminal14.png) |

**Connection limits** · One browser on the same IPv4 subnet. Guest Wi-Fi with client isolation can block the connection. The pairing page expires after three minutes and approval after 45 seconds. Closing the tab, losing the connection or 15 minutes without input closes the desktop. No audio, shared clipboard or external relay. 1280 × 720 JPEG frames are intended for desktop apps. Screen and input tests used an ARM64 virtual machine with a simulated Wi-Fi interface and desktop Chrome. Physical Switch testing is pending.

## [0.13 · USB Analyzer and FlopaStore](https://github.com/aifadetri/flopaNX/releases/tag/v0.13)

| Apps → USB → USB Analyzer | Apps → Local → FlopaStore |
|:---:|:---:|
| ![USB Analyzer showing a hot-plugged QEMU mouse](media/usb13.png) | ![FlopaStore browsing the community catalog](media/store13.png) |

1. Open the **[original USB Analyzer](https://github.com/flipperdevices/flipctl-apps/blob/916fa35ad3f2c59b27456ca4c8cd18a56370559e/apps/USB/usb-analyzer.fap.py)** in FlipCTL 24. Plug a mouse or flash drive into the USB-C port using a data-capable OTG adapter. Check the device name, vendor/product ID, class and negotiated speed. Unplug the mouse to see the port return to idle. Left and Right select a port. Up and Down scroll. Use the rightmost soft key to jump sections.
2. Open **[FlopaStore 0.2.0](https://github.com/aifadetri/FlopaStore/releases/tag/v0.2.0)**. Browse categories, read release notes and check **Updates** for both apps and the client. The official catalog remains available separately.

**Upgrade behavior** · The panel replaces the released 0.1.0 client in Apps/Local. After successful installation it removes byte-identical FlopaStore duplicates with matching names in app folders. Local edits and future self-updates are preserved. The store's settings, installed apps and source list stay in place. If USB Analyzer is already installed in Apps/USB, the panel leaves it alone.

**Test scope** · Both screenshots are from an ARM64 VM. We connected and disconnected a virtual USB mouse while the stock analyzer was running. Hardware testing is pending. USB descriptors and power details depend on the Switchroot kernel. The preview of kernel errors may be unavailable because the panel runs without access to the private kernel log. See [how USB discovery works](motion/#usb-discovery).

## [0.12 · flopaDrop](https://github.com/aifadetri/flopaNX/releases/tag/v0.12)

Move files and Python apps between a browser and FlipCTL. [flopaDrop 0.1.0](https://github.com/aifadetri/flopaDrop) comes with the signed panel. Install through **+ → Updates → 0.12**.

| + → X → Y | Pair a browser |
|:---:|:---:|
| ![More controls with the flopaDrop shortcut](media/drop-menu12.png) | ![FlipCTL showing the QR and an expired example code](media/drop-pair12.png) |

1. Connect the console and browser to the same trusted Wi-Fi. With FlipCTL 24 running, press **+**, then **X** for More controls, then **Y** for flopaDrop. You can also tap the footer buttons.
2. Scan the QR or enter the displayed address including `http://` and port `8844`. Enter the six-digit code if prompted. Compare the four-character ID and press **A** on the console to pair.
3. Send files or paste text. Choose Inbox, Documents or FlipCTL app and optionally type a subfolder. Press **A** to save each item, **B** to decline. Use **Inbox** in the browser to retrieve files.
4. To try an app, send [Hello Drop](https://github.com/aifadetri/flopaDrop/releases/download/v0.1.0/example.fap.py) as a **FlipCTL app**. Close flopaDrop and launch the sample from Apps.

**Privacy** · The server runs while the app is open. Local mode uses plain HTTP and a paired browser can read the Inbox. Use a trusted network and install only scripts you trust. For separate networks see the [self-hosted relay guide](https://github.com/aifadetri/flopaDrop/blob/v0.1.0/docs/relay.md).

**Storage** · Inside FlipCTL, the Inbox is `~/Downloads/flopaDrop` and Documents is `~/Documents/flopaDrop`. Python apps go to `~/Apps/Local`. Existing files stay intact. If your own script already occupies `flopaDrop.fap.py`, the panel tries `flopaDrop-nx.fap.py`. If both names are taken by different scripts, rename one in Files and retry the shortcut. Rolling back the panel leaves files and local apps in place.

## [0.11 · Files for FlipCTL](https://github.com/aifadetri/flopaNX/releases/tag/v0.11)

Select **Files** in the English FlipCTL 24 main menu. You can also press **+**, then **Y** in quick controls, including on the 862 fallback. The flopaNX panel handles the highlighted Files row and leaves the upstream executable unchanged.

| Places | Image preview |
|:---:|:---:|
| ![Browse Flipper and Switch storage](media/files11.png) | ![Preview a screenshot saved in Apps](media/preview11.png) |

**A** opens the selected item. **B** returns to the previous folder and restores the selection. **Left / Right** change pages. Tap a row to open it. **Y** returns to Places.

- **X → Actions** shows file details, hidden files, sorting and refresh. To copy a single file, choose **Copy file**, browse to a destination, then choose **X → Paste**. Copies are limited to 128 MiB.
- **New folder** and **Rename** open a keyboard. Use touch or the D-pad and A. Press **X** to save or **B** to cancel. Existing destinations are protected. There is no delete command.
- **Preview** reads up to 128 KiB of text or 8 KiB of binary data in hex. Supported images up to 12 MiB and 12 megapixels open scaled to fit. Scripts open as text.
- **Access** uses the logged-in account. Files can write under `/opt/flopa/home/user`, `/home/flopa`, `/media` and `/mnt` when permissions allow. The other locations are read-only in Files. Device and runtime trees are excluded.

### Controls and updates

**A** selects and **B** goes back in FlipCTL, HOME, quick controls, Catalog, Wi-Fi and Updates.

If your controller reports the buttons in reverse, hold **HOME → Controls → A / B in all menus** and tap the row to switch from **Switch** to **Alternate**. The change applies immediately.

Save your work, connect to Wi-Fi and open **+ → Updates → 0.17**. Press **A** to review and **A** again to install. If your cursor skips, tap **Updates** and use the on-screen buttons. On older versions, wait a minute and press **Y** if the new version is missing. The update closes terminal and desktop sessions. Linux stays up.

**Adaptive** merges duplicate D-pad and keyboard signals and preserves fast taps. If hardware still repeats a step, hold **HOME → Controls → D-pad filter** and choose **Strict**. It ignores identical controller presses less than 125 ms apart.

HOME checks for new signed releases when opened. Tap the notice to review an update. **Y** in Updates requests a fresh catalog. On a failed or stale response the picker makes up to three attempts and keeps the last verified list. **Last verified** uses the console clock.

### HOME and Control Center

| Tap HOME · Quick settings | Hold HOME · Control Center |
|:---:|:---:|
| ![Quick settings over FlipCTL](media/home10.png) | ![Nine settings tiles](media/center10.png) |
| **Double-tap HOME · Tasks** | **Hold + · System monitor** |
| ![Switch between three running sessions](media/tasks10.png) | ![Live graphs on an ARM64 snapshot](media/monitor10.png) |
| **Appearance · Mint palette** | **HOME over Terminal** |
| ![Change palettes, LCD tone and idle behavior](media/mint10.png) | ![Terminal under quick settings](media/termHome10.png) |

**No HOME event?** Press **+** on the handheld panel and tap **HOME / Settings** at the top. On a keyboard use **F10** from the panel. **B** goes back. Press HOME again or tap outside the drawer to dismiss it.

- **Quick settings** · Adjust brightness and volume with Left and Right or tap the bars. Toggle Wi-Fi and Bluetooth with A. Turning off Bluetooth can disconnect wireless controllers. The dolphin reacts to battery and temperature.
- **Control Center** · Change the HOME palette, LCD tone, animations, aquarium delay and display timeout. Choose the A/B layout for all menus, swap X/Y inside FlipCTL, adjust desktop pointer speed and test vibration. Settings are stored in `~/.config/flopanx/home.json`.
- **Task manager** · Select a session with A. Running sessions show CPU and memory figures. Thumbnails are the last views captured when HOME opened, kept in memory only. Use Y for FlipCTL’s own app switcher. X asks before ending a supported task. Unsaved work can be lost.
- **System monitor** · Press A to pause or resume sampling. Two dashes mean that a reading is unavailable. The virtual machine lacks the physical console's sensors. Controls depend on the driver and session permissions. Brightness can fall back to software dimming on displays with XRandR gamma support. The test display has neither a backlight nor a gamma ramp.
- **Eco / Balanced / Fast** · These profiles cap LCD drawing at 15, 30 and 60 fps and adjust HOME animation rates. CPU clocks and system power limits stay unchanged.
- **System** · Check for updates, inspect storage, clear inactive OTA downloads, see the panel log or restart FlipCTL. HOME runs separately and can restart a stuck session after confirmation. A session restart closes all flopaNX windows. Switching tasks and recovery are disabled while the software updater is open.

### Handheld interface

| Quick controls | App cartridges |
|:---:|:---:|
| ![Quick controls](media/plus10.png) | ![Official catalog](media/catalog09.png) |
| **Wi-Fi** | **Terminal** |
| ![Wi-Fi scan](media/wifi09.png) | ![Terminal keyboard](media/terminal09.png) |
| **More controls** | **Install or roll back** |
| ![More controls](media/more09.png) | ![Confirmation](media/install09.png) |

If FlipCTL 24 is not cached, leave Wi-Fi connected for the additional 6.24 MB download.

| Screen | What to press |
|---|---|
| flopaDrop | **+** then **X** then **Y** opens Wi-Fi transfers with FlipCTL 24. |
| Files | **+** then **Y** opens Places. **X** shows the actions for the current selection. |
| Quick controls | **+** opens the menu. Use the D-pad and **A** or tap a tile. **X** opens the second page with Desktop, Flipper view, LCD tone, Idle, Switch app and extra buttons. |
| Wi-Fi | **Y** scans again. Select a network and press **A**. Enter the password on the touchscreen. |
| Catalog | **Left / Right** select a cartridge. **A** installs or runs. **X** switches between Browse and Installed. |
| Terminal | **Y** hides or shows the keyboard. **+** returns to the panel. Tap Ctrl or Alt and then a key for a shortcut. |
| Updates | **X** reads the release notes. The D-pad changes pages. **B** returns without installing. |
| Aquarium | Hold left or right to swim. Press **A** or **B** to return. **X → Idle** in quick controls toggles automatic playback. |

The original FlipCTL 24 executable and aquarium artwork are unchanged. See [the motion adapters](motion/), [art and font credits](pixels/) and [verification guide](VERIFY.md).

## Install flopaNX

| Starting point | What to use |
|---|---|
| Fresh microSD | [Full image downloader](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7) for macOS, Windows or Linux |
| Already on 0.6 | [One-time frontend upgrade](https://github.com/aifadetri/flopaNX/releases/tag/v0.7) |
| Already on 0.7 or later | **+ → Updates → 0.17** |

For a fresh install, extract the ZIP for your computer and run the downloader. It fetches Switchroot, Hekate and flopaNX and produces **flopaNX-0.7.img** in your Downloads/flopaNX-0.7 folder. Allow 20 GB of free space. The image boots 0.7. Install 0.17 from the console after connecting to Wi-Fi. The [install guide](image/) covers verification, flashing and first boot.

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
| ![Quick controls](media/more09.png) | ![Desktop with pixel sunset](media/desktop.png) |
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
| ![Selected Update Flipper OS row in build 24](media/settings24.png) | ![Signed GitHub catalog](media/updates09.png) |

| Updating from 0.8 | Reading GitHub release notes |
|:---:|:---:|
| ![0.8 sees 0.9 on GitHub](media/livefeed09.png) | ![Release notes on the console](media/detail09.png) |

If a new version or its notes are missing just after publication, wait a minute and press **Y** to refresh.

flopaNX recognizes the highlighted English settings row in builds 862 and 24 and opens its own full-screen picker. **Reinstall FlipperOS** is a separate command. The picker can use local copies if GitHub is unavailable.

<details>
<summary><strong>Twenty-three compatible frontend versions</strong> · 0.1 to 0.17</summary>

| Version | Interface |
|---|---|
| 0.17 | Wi-Fi Monitor, live receive graph and optional owner controls |
| 0.16 | SSH and SFTP on trusted Wi-Fi with local approval, FlopaStore 0.3.0 |
| 0.15 | Admin view in Terminal and optional owner setup for password-protected sudo |
| 0.14 | External Display over Wi-Fi, separate FlipCTL and browser controls |
| 0.13 | USB hotplug in USB Analyzer and FlopaStore 0.2.0 |
| 0.12 | flopaDrop for QR pairing, browser transfers and local Python app installation |
| 0.11 | Files in FlipCTL with storage browsing, previews, copy, folder creation and rename |
| 0.10.3 | Shared A/B layout for all menus, including HOME and Updates |
| 0.10.2 | Keep Apps and Settings open when A also sends a mirrored Back event |
| 0.10.1 | D-pad filtering, signed update checks and HOME notifications |
| 0.10 | HOME, Control Center, task manager and system monitor |
| 0.9.2 | Terminal launch, resume and keyboard focus after Desktop mode |
| 0.9.1 | D-pad navigation and mirrored input fixes |
| 0.9 | Pixel menus, terminal keyboard and release notes |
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

**Testing** · An ARM64 snapshot updated from 0.8 to 0.9 through the public GitHub feed, verified the package and displayed the 0.9 release notes. The official catalog loaded 29 apps during testing. We tested the offline 0.9 → 0.8 → 0.9 switch and reopened the Linux desktop. On an ARM64 snapshot, a Linux virtual controller sending both D-pad buttons and hat events reproduced the double step in 0.9. The same input moved exactly one tile in 0.9.1. In 0.9.2 the terminal opened by controller and touch and retained the same shell across a Desktop mode round trip. In 0.10 we switched sessions, confirmed and cancelled task termination and recovered from a stopped panel using the separate HOME process in an ARM64 snapshot. In 0.10.1 we replayed a D-pad signal with matching keyboard events in HOME, the quick menu, the catalog, the version picker and FlipCTL. Physical testing of 0.10.1 is pending. Run the [controller tests](tests/test_controls.py) with `python3 -m unittest discover -s tests`.

## Under the hood

- [Frontend](frontend/) and [motion adapters](motion/) contain the 0.17 panel, desktop, terminal, editor and sample Python app.
- [External Display](pixels/external.py) runs the [browser client](pixels/display.html) on demand. The package embeds Ubuntu ARM64 Xvfb and reuses the QR generator in flopaDrop.
- [HOME](pixels/home.py), [views](pixels/homeview.py), [hardware controls](pixels/systeminfo.py) and [panel integration](motion/bridge.py) run in the current user session.
- [Updater](updater/) verifies the catalog and packages, then starts the selected interface as the desktop user. The launcher checks the panel at startup. The original FlipCTL 862 remains installed for recovery.
- [Verification guide](VERIFY.md) explains the signed feed and manual checks. Release assets contain the offline copies needed by the launcher.
- [Report an issue](https://github.com/aifadetri/flopaNX/issues) with your version, the steps you took and what appeared on screen. Remove private details from screenshots.

---

Independent community project by [@aifadetri](https://github.com/aifadetri). Unaffiliated with Nintendo and Flipper Devices.
