# Using flopaNX

[Install](image/) · [Update or roll back](#switch-versions) · [Version history](VERSIONS.md) · [Back to flopaNX](README.md)

This guide covers the 0.18.4 panel with FlipCTL 24. Some screenshots show earlier versions. If you have just written a fresh card, [finish the first update](image/#first-boot) before following the tour.

| On the Switch | With a computer |
|---|---|
| [Controls](#controls) and [HOME](#home) | [External Display](#external-display) |
| [Apps and shortcuts](#handheld-interface) | [Transfer files with flopaDrop](#flopadrop) |
| [Files](#files) and [Python](#python) | [SSH and SFTP](#ssh-and-sftp) |
| [USB Analyzer and FlopaStore](#usb-analyzer-and-flopastore) | [Terminal admin](#terminal-admin) |
| [Wi-Fi diagnostics](#wi-fi-monitor) | [Source and credits](#under-the-hood) |

## Controls

**A** selects and **B** goes back in FlipCTL, HOME, quick controls, Catalog, Wi-Fi and Updates.

If your controller reports the buttons in reverse, hold **HOME → Controls → A / B in all menus** and tap the row to switch from **Switch** to **Alternate**. The change applies immediately.

Save your work, connect to Wi-Fi and open **+ → Updates → 0.18.4**. Press **A** to review and **A** again to install. If your cursor skips, tap **Updates** and use the on-screen buttons. On older versions, wait a minute and press **Y** if the new version is missing. The update closes terminal and desktop sessions. Linux stays up.

**Adaptive** merges duplicate D-pad and keyboard signals and preserves fast taps. If hardware still repeats a step, hold **HOME → Controls → D-pad filter** and choose **Strict**. It ignores identical controller presses less than 125 ms apart.

HOME checks for new signed releases when opened. Tap the notice to review an update. **Y** in Updates requests a fresh catalog. On a failed or stale response the picker makes up to three attempts and keeps the last verified list. **Last verified** uses the console clock.

## HOME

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

## Handheld interface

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

## Python

1. Open **+ → X → Desktop → On Switch** and choose **Python**.
2. Select **New** to load [Pocket counter](frontend/sample.fap.py). Change `count = 0` near the top to `count = 10`.
3. Choose **Run on Flipper** or press **F5**. The editor saves the script in **Apps → Local** and opens it in FlipCTL.
4. Choose **Add** to increment the counter or **Reset** to return to zero. Close the app before launching it again.

| Edit on the Linux desktop | Run in FlipCTL |
|:---:|:---:|
| ![Python editor](media/editor.png) | ![Pocket counter in FlipCTL](media/demo.png) |

These screenshots show the original sample on an ARM64 test system running 0.6.

## Files

Select **Files** in the English FlipCTL 24 main menu. You can also press **+**, then **Y** in quick controls, including on the 862 fallback. The flopaNX panel handles the highlighted Files row and leaves the upstream executable unchanged.

| Places | Image preview |
|:---:|:---:|
| ![Browse Flipper and Switch storage](media/files11.png) | ![Preview a screenshot saved in Apps](media/preview11.png) |

**A** opens the selected item. **B** returns to the previous folder and restores the selection. **Left / Right** change pages. Tap a row to open it. **Y** returns to Places.

- **X → Actions** shows file details, hidden files, sorting and refresh. To copy a single file, choose **Copy file**, browse to a destination, then choose **X → Paste**. Copies are limited to 128 MiB.
- **New folder** and **Rename** open a keyboard. Use touch or the D-pad and A. Press **X** to save or **B** to cancel. Existing destinations are protected. There is no delete command.
- **Preview** reads up to 128 KiB of text or 8 KiB of binary data in hex. Supported images up to 12 MiB and 12 megapixels open scaled to fit. Scripts open as text.
- **Access** uses the logged-in account. Files can write under `/opt/flopa/home/user`, `/home/flopa`, `/media` and `/mnt` when permissions allow. The other locations are read-only in Files. Device and runtime trees are excluded.

## USB Analyzer and FlopaStore

| Apps → USB → USB Analyzer | Apps → Local → FlopaStore |
|:---:|:---:|
| ![USB Analyzer showing a hot-plugged QEMU mouse](media/usb13.png) | ![FlopaStore browsing the community catalog](media/store13.png) |

1. Open the **[original USB Analyzer](https://github.com/flipperdevices/flipctl-apps/blob/916fa35ad3f2c59b27456ca4c8cd18a56370559e/apps/USB/usb-analyzer.fap.py)** in FlipCTL 24. Plug a mouse or flash drive into the USB-C port using a data-capable OTG adapter. Check the device name, vendor/product ID, class and negotiated speed. Unplug the mouse to see the port return to idle. Left and Right select a port. Up and Down scroll. Use the rightmost soft key to jump sections.
2. Open **[FlopaStore](https://aifadetri.github.io/FlopaStore/)**. Browse categories, read release notes and check **Updates** for both apps and the client. The official catalog remains available separately.

**Upgrade behavior** · The panel replaces unmodified 0.1.0 and 0.2.0 clients in Apps/Local with 0.3.0. After successful installation it removes byte-identical FlopaStore duplicates with matching names in app folders. Local edits and future self-updates are preserved. The store's settings, installed apps and source list stay in place. If USB Analyzer is already installed in Apps/USB, the panel leaves it alone.

**Test scope** · Both screenshots are from an ARM64 VM. We connected and disconnected a virtual USB mouse while the stock analyzer was running. Hardware testing is pending. USB descriptors and power details depend on the Switchroot kernel. The preview of kernel errors may be unavailable because the panel runs without access to the private kernel log. See [how USB discovery works](motion/#usb-discovery).

## flopaDrop

Move files and Python apps between a browser and FlipCTL. [flopaDrop 0.1.0](https://github.com/aifadetri/flopaDrop) comes with the signed panel.

| + → X → Y | Pair a browser |
|:---:|:---:|
| ![More controls with the flopaDrop shortcut](media/drop-menu12.png) | ![FlipCTL showing the QR and an expired example code](media/drop-pair12.png) |

1. Connect the console and browser to the same trusted Wi-Fi. With FlipCTL 24 running, press **+**, then **X** for More controls, then **Y** for flopaDrop. You can also tap the footer buttons.
2. Scan the QR or enter the displayed address including `http://` and port `8844`. Enter the six-digit code if prompted. Compare the four-character ID and press **A** on the console to pair.
3. Send files or paste text. Choose Inbox, Documents or FlipCTL app and optionally type a subfolder. Press **A** to save each item, **B** to decline. Use **Inbox** in the browser to retrieve files.
4. To try an app, send [Hello Drop](https://github.com/aifadetri/flopaDrop/releases/download/v0.1.0/example.fap.py) as a **FlipCTL app**. Close flopaDrop and launch the sample from Apps.

**Privacy** · The server runs while the app is open. Local mode uses plain HTTP and a paired browser can read the Inbox. Use a trusted network and install only scripts you trust. For separate networks see the [self-hosted relay guide](https://github.com/aifadetri/flopaDrop/blob/v0.1.0/docs/relay.md).

**Storage** · Inside FlipCTL, the Inbox is `~/Downloads/flopaDrop` and Documents is `~/Documents/flopaDrop`. Python apps go to `~/Apps/Local`. Existing files stay intact. If your own script already occupies `flopaDrop.fap.py`, the panel tries `flopaDrop-nx.fap.py`. If both names are taken by different scripts, rename one in Files and retry the shortcut. Rolling back the panel leaves files and local apps in place.

## External Display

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

## SSH and SFTP

Install [flopaSSH](https://aifadetri.github.io/FlopaStore/apps/flopassh/) in **FlopaStore → Browse → Switch only**. The panel includes the OpenSSH server and upgrades unmodified FlopaStore 0.1.0 and 0.2.0 clients to 0.3.0.

1. On the same trusted Wi-Fi, transfer your laptop’s Ed25519 **public .pub file** to the flopaDrop Inbox. Keep the private key on your computer.
2. Open **Apps → Network → flopaSSH**. Use **A** on Server. Match the fingerprint against `ssh-keygen -lf ~/.ssh/id_ed25519.pub` on your laptop before pressing **X**. This approves full access as the Ubuntu user flopa.
3. Use the SSH command on the screen. **Right → A** shows the QR code and host fingerprint. Verify both lines of the fingerprint before accepting on your laptop. See the [SSH and SFTP guide](https://github.com/aifadetri/FlopaStore/tree/main/apps/flopassh).
4. **B** leaves the service running for the rest of the timer. Stop with **A** twice on Server or tap **SSH ON** in **+** to open the connection card and choose **Stop SSH**.

| Approve one laptop key | Connect from the same Wi-Fi |
|:---:|:---:|
| ![Review the client fingerprint](media/review16.png) | ![Connection details and host key](media/ssh16.png) |

These are ARM64 simulation screenshots. Use the IP and fingerprints on your own console. The default is off. Each session lasts 15, 30 or 60 minutes and allows a single key on the selected Wi-Fi subnet. No owner setup is needed. The service runs with desktop user permissions and does not change system SSH settings.

## Device setup

After installing 0.18.4, let FlipCTL start. The wizard appears on first use if the stock card has room to grow or the local account still needs setup. The base image starts with 0.7 until you install the OTA.

To open Device setup at any time, press **+**, then **R** on either controls page. After completion or **B · Later** on the first screen, the banner and its touch area disappear. The shortcut stays visible if setup fails or a restart is pending. An earlier dismissal carries over when you update.

1. Save your work, end remote sessions and back up the card. Use a dedicated flopaNX microSD. Connect power and charge to at least 40%.
2. Tap a row to toggle it or use the D-pad and **A**. Select **Continue**.
3. **Sudo password** sets the first password for the local Ubuntu user `flopa`. Enter a unique 12–64 character password twice on the touchscreen. Use printable ASCII without outer spaces. If sudo is already enabled, the existing password stays in place. Root login stays locked and desktop auto-login stays enabled.
4. **Expand Linux storage** grows partition 2 and its ext4 filesystem to use all space after it. The 1 GiB boot partition stays the same size. This requires the original two-partition layout. Skip expansion on shared cards, emuMMC cards or any card where you need to reserve free space.
5. Check the summary. Press **X** or tap **Apply on next boot** to queue the selected changes. **B** before applying cancels the entry. Once queued, **Later** only postpones the restart. Choose **Restart now** and select flopaNX in Hekate if prompted. Leave the card inserted and power connected until the interface returns.
6. Review the result on the Switch. Test the password with **+ → Terminal → Admin → Check sudo**. To see the Linux filesystem size, use `df -h /` in Terminal. Filesystem overhead and reserved space reduce available capacity.

**Troubleshooting.** If the wizard cannot mount FLOPAOS, use the local console session and check the card for a pending update. Let that update complete first. If setup reports a problem, check both results separately and reopen Device setup. After an interrupted expansion, the wizard can finish growing ext4 on an already expanded stock partition. Do not format the card. A panel downgrade cannot undo partition growth or cancel a queued boot job.

### Read-only GPT report

Use this screen if **SD1 Shared or unknown GPT layout** appears. Keep the microSD in the Switch. There is no need to reflash, restart or retry expansion.

1. On 0.18.4, press **+**, then **R**. If Device setup is already open, stay on its first screen. Tap **GPT report** or press **X** there. Do not select **Continue**. On the confirmation screen **X** has a different function.
2. Alternatively, open **HOME → Settings → System → Device diagnostics** and select **X GPT report**.
3. Enter the current sudo password for `flopa` on the Switch. Tap **READ**. This requires sudo access and a running system with the original two Linux-visible microSD partitions. If needed, check **+ → Terminal → Admin**.
4. Take a photo of the **GPT REPORT** screen with **READ ONLY** visible. Include the highlighted row and the message at the bottom. Use left and right for additional pages. Press **B** to return.

![Read-only GPT report on a synthetic card](media/gpt-report183.png)

This example has an EFI entry in a backup table. The report shows the stored entries, which may describe an older layout. **CRC OK** means the metadata passed its checksum checks. It does not establish that the space is free. The report excludes volume names, device serials and unique disk and partition IDs. Share only the result screen. No report is sent automatically.

### Backup GPT recovery

**Only for a dedicated flopaNX microSD.** If the card is shared, has emuMMC or contains old files you want to recover, cancel. An old partition may still contain useful data even if its beginning was overwritten. Save a full backup on another device before continuing. Expansion is permanent.

1. Install **0.18.4** from Updates. Keep the charger connected and the battery at 40% or higher.
2. For a previous **SD1 GPT signature detected** report, press **+**, then **R**. Select **Expand Linux storage → Continue → X Review GPT recovery**. The first boot check on a newly detected card may ask you to reopen setup before this option appears.
3. Review the risk. Press **B** to cancel or **A** to confirm after backing up. Wait for **Restart required** and restart into flopaNX. Follow any additional restart prompt.
4. Check the partition and filesystem in **Y → Diagnostics**. An unsupported layout or bad checksum stops recovery. Leave the card intact and share the diagnostic screen if you need help.

The [boot checks](VERIFY.md#backup-gpt-recovery) only allow a narrow set of old layouts. Installing the OTA alone cannot authorize recovery.

### Device diagnostics from 0.18.1

Press **Y** in Device setup or open **HOME → Settings → System → Device diagnostics**. Press **A** to refresh. The screen shows the current partition size, its target, usable ext4 capacity, the setup result and both radios. You can share a photo of this screen without showing your Wi-Fi name, address or password.

- **No pending request** means nothing is queued. Turning expansion on selects it. Press **Continue → X Apply on next boot** and wait for **Restart required** before restarting.
- **FAT1–FAT4** identify issues mounting, checking, queuing or reading back the Switchroot update. Leave any pending update intact.
- **SD1–SD3** cover card checks, backup and partition growth. **SD4** checks the kernel's view. If the screen says **One more restart**, boot into flopaNX once more with power connected. The second pass can only grow ext4. **SD5** covers the filesystem and **SD6** confirms verification.
- **Last change** shows what happened during this HOME session. A soft block is a software switch. A hard block comes from the device. Opening the Wi-Fi list now leaves a disabled radio off. Use HOME to turn it on again before scanning.

## Terminal admin

Open **+ → Terminal → Admin** to see the host account status. After enrollment, **Check sudo** verifies the password and **Change password** opens the Ubuntu password prompt in a separate terminal. Input stays hidden. Your original shell remains open.

For first setup use [Device setup](#device-setup) directly on 0.18.4. The [Windows, Linux or macOS owner kit](owner/) remains available for earlier panels. Switching panel versions leaves the account settings intact.

| First use | Enrolled account |
|:---:|:---:|
| ![Owner setup instructions in Terminal](media/setup15.png) | ![Check sudo or change password](media/admin15.png) |

Both screenshots come from ARM64 test systems. Physical Switch verification is pending.

## Wi-Fi Monitor

Press **+ → Wi-Fi → X** or tap **Monitor**. Use **Y** to open Terminal and **B** to go back.

The panel displays the wireless interface, the link signal when available and the Linux receive counter. The graph shows packets per second, scaled to the highest recent sample. A change of interface or a counter reset starts a new graph. The link signal belongs to the Wi-Fi connection. A dash means no reading is available.

<img src="media/monitor17.png" width="720" alt="Wi-Fi Monitor showing diagnostics, link signal, received packet count and receive rate">

<sub>Panel rendering with sample values.</sub>

**Stock systems show Diagnostics only.** The public update runs as the desktop user. It neither installs a driver nor enables monitor mode. The diagnostics screen reads local Linux counters and does not save packets or network names.

## Switch versions

**First time on 0.6?** Follow the [one-time upgrade instructions](https://github.com/aifadetri/flopaNX/releases/tag/v0.7). After that, use the console itself.

1. Save your work. The panel restarts when switching versions, which closes terminal, desktop and flopaSSH sessions.
2. Open **+ → Updates** and press **Y** to refresh. On FlipCTL 24 the menu path is **Settings → System → Update Flipper OS**. On 862 it is **Settings → Update FlipperOS**.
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

[View all supported versions and test results](VERSIONS.md)

## Under the hood

- [Frontend](frontend/) and [motion adapters](motion/) contain the 0.18.4 panel, desktop, terminal, editor and sample Python app.
- [External Display](pixels/external.py) runs the [browser client](pixels/display.html) on demand. The package embeds Ubuntu ARM64 Xvfb and reuses the QR generator in flopaDrop.
- [HOME](pixels/home.py), [views](pixels/homeview.py), [hardware controls](pixels/systeminfo.py) and [panel integration](motion/bridge.py) run in the current user session.
- [Updater](updater/) verifies the catalog and packages, then starts the selected interface as the desktop user. The launcher checks the panel at startup. The original FlipCTL 862 remains installed for recovery.
- [Verification guide](VERIFY.md) explains the signed feed and manual checks. Release assets contain the offline copies needed by the launcher.
- [Report an issue](https://github.com/aifadetri/flopaNX/issues) with your version, the steps you took and what appeared on screen. Remove private details from screenshots.

---

Independent community project by [@aifadetri](https://github.com/aifadetri). Unaffiliated with Nintendo and Flipper Devices.
