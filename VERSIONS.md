# flopaNX version history

[Update or roll back](GUIDE.md#switch-versions) · [Signed releases](https://github.com/aifadetri/flopaNX/releases) · [Back to flopaNX](README.md)

These are versions of the handheld interface. The [microSD builder](image/) starts at 0.7.

| Version | Interface |
|---|---|
| 0.18.4 | [Device setup](GUIDE.md#device-setup) hides its banner after completion or dismissal. Press **+**, then **R** to open it again. |
| 0.18.3 | [Read-only GPT report](GUIDE.md#read-only-gpt-report) for SD1, with checksum results, entry types, LBA ranges and the first blocked entry |
| 0.18.2 | [Backup GPT recovery](GUIDE.md#backup-gpt-recovery) with separate consent and verification before expansion |
| 0.18.1 | [Device diagnostics](GUIDE.md#device-diagnostics-from-0181), microSD expansion recovery and Wi-Fi and Bluetooth controls |
| 0.18 | [Device setup](GUIDE.md#device-setup) for a local sudo password and microSD expansion |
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

## Test notes

**0.18.4** · Tested completion and dismissal in an ARM64 VM. Verified the former touch target is inactive and R still opens Device setup. Physical Switch testing is pending.

**0.18.3** · The ARM64 panel read a simulated 128 GiB card with an EFI System partition and a Microsoft basic data entry in its backup GPT. The first 34 and last 33 sectors were byte-identical after the check. Physical Switch testing is pending.

**0.18.2** · On an ARM64 VM with a 128 GiB virtual card, an eligible backup GPT was saved and its signature cleared before growth. A shared layout and a damaged header were refused. Hardware testing is pending.

**0.18.1** · Tested the signed panel on 16 GiB and 128 GiB ARM64 virtual cards. A forced partition refresh failure exercised the extra boot for ext4. Both cards passed filesystem checks. NetworkManager controlled simulated Wi-Fi devices and a delayed D-Bus service simulated BlueZ. Physical Switch testing is pending.

**0.18** · Tested on disposable ARM64 snapshots of 0.7 with an emulated SD controller, a test kernel and a virtual display. The installed launcher accepted 0.18 with 0.17 selected as the previous version. The wizard staged a local update. A test initramfs reproduced the Switchroot extraction step, then systemd applied both jobs. The 128 GiB card retained the boot partition and a sample file. The new sudo password worked. A separate 16 GiB test retained a previously configured sudo password after growing Linux. The real Hekate boot path and a physical Switch still need testing.

**0.17** · A physical Switch Lite downloaded and verified the signed update and booted 0.17 with FlipCTL 24 after a manual reboot. A remote attempt to close 0.16 had left the panel unresponsive. Use **+ → Updates** on the console. [Full test notes](https://github.com/aifadetri/flopaNX/releases/tag/v0.17)

**Earlier versions** · An ARM64 snapshot updated from 0.8 to 0.9 through the public GitHub feed, verified the package and displayed the 0.9 release notes. The official catalog loaded 29 apps during testing. We tested the offline 0.9 → 0.8 → 0.9 switch and reopened the Linux desktop. On an ARM64 snapshot, a Linux virtual controller sending both D-pad buttons and hat events reproduced the double step in 0.9. The same input moved exactly one tile in 0.9.1. In 0.9.2 the terminal opened by controller and touch and retained the same shell across a Desktop mode round trip. In 0.10 we switched sessions, confirmed and cancelled task termination and recovered from a stopped panel using the separate HOME process in an ARM64 snapshot. In 0.10.1 we replayed a D-pad signal with matching keyboard events in HOME, the quick menu, the catalog, the version picker and FlipCTL. Physical testing of 0.10.1 is pending. Run the [controller tests](tests/test_controls.py) with `python3 -m unittest discover -s tests`.
