<div align="center">

# flopaNX

**Run Flipper One’s FlipCTL interface on a Nintendo Switch**

[Install on a new card](image/) · [Update to 0.18.4](#switch-versions) · [User guide](GUIDE.md) · [Report a result](https://github.com/aifadetri/flopaNX/issues/new?template=hardware.yml)

<img src="media/hero.png" width="100%" alt="flopaNX with the orange Wi-Fi Scanner dolphin on a yellow Switch Lite">

<table>
<tr>
<td width="62%" align="center"><img src="media/hardware.jpg" width="100%" alt="Real yellow Switch Lite running FlipCTL Wi-Fi Scanner on a wooden desk"></td>
<td width="38%" align="center"><img src="media/plus10.png" width="100%" alt="Touch controls with the pixel dolphin and six shortcuts"><br><img src="media/desktop.png" width="100%" alt="Linux desktop with the flopaNX pixel sunset"></td>
</tr>
</table>

**Switch Lite running Wi-Fi Scanner** · Quick controls and the Linux desktop

<sub>Left · Photo of the console. Right · ARM64 test screenshots. Banner · <a href="media/scanner-dolphin.png">Simulated scanner display</a> on a <a href="https://www.nintendo.com/jp/hardware/switch/lite/">Nintendo render</a>.</sub>

</div>

flopaNX runs the original **FlipCTL 24** executable on [Switchroot Linux](https://wiki.switchroot.org/wiki). Use the D-pad and touchscreen to launch apps, edit a Python script on the Switch, or open a separate Linux desktop in your laptop’s browser while FlipCTL stays on the handheld.

**Experimental community port.** You need a first-generation Switch that can already boot Linux through Hekate. Apps use the hardware available on the Switch. flopaNX does not emulate Flipper One peripherals or replace the console’s system software.

## On the console

| [App catalog](GUIDE.md#handheld-interface) | [FlopaStore](GUIDE.md#usb-analyzer-and-flopastore) | [Files](GUIDE.md#files) |
|:---:|:---:|:---:|
| ![Browse apps as cartridges](media/catalog09.png) | ![Browse community apps](media/store13.png) | ![Browse Switch and FlipCTL storage](media/files11.png) |
| **[Wi-Fi Monitor](GUIDE.md#wi-fi-monitor)** | **[Terminal](GUIDE.md#handheld-interface)** | **[Aquarium](GUIDE.md#handheld-interface)** |
| ![Receive graph with sample data](media/monitor17.png) | ![Terminal with on-screen keyboard](media/terminal09.png) | ![Pixel dolphin swimming in the aquarium](media/aquarium08.png) |

<sub>ARM64 test screens from several releases. Wi-Fi Monitor shows sample data.</sub>

## Install flopaNX

**Hardware status** · [0.17 ran on a Switch Lite](VERSIONS.md#test-notes) after a reboot. V1, V2 and OLED still need boot and Joy-Con testing. Dock support is unverified. Switch 2 is outside the scope of this project.

| Starting point | Next step |
|---|---|
| **New microSD** | [Download the builder for macOS, Windows or Linux](image/). Build the **0.7** image, flash it, then update to **0.18.4** over Wi-Fi. |
| **Already on 0.7 or later** | [Update on the console](#switch-versions). Keep your existing card. |
| **Still on 0.6** | [Install the 0.7 launcher once](https://github.com/aifadetri/flopaNX/releases/tag/v0.7), then use Updates. |

> [!WARNING]
> Use a **separate 16 GB or larger microSD**. Writing the image erases every partition on the target, including emuMMC. Back up the card and double-check the target before flashing.

**Why two versions?** The card builder creates the Linux system with panel **0.7**. The [0.18.4 release](https://github.com/aifadetri/flopaNX/releases/tag/v0.18.4) updates the panel and offers optional device setup. Only the finished `.img` goes into your flashing tool.

## What to try first

| [Quick settings](GUIDE.md#home) | [External Display](GUIDE.md#external-display) |
|:---:|:---:|
| ![Quick settings on top of FlipCTL](media/home10.png) | ![Openbox desktop in a browser](media/external14.png) |
| Tap **HOME** for quick settings. Hold it for Control Center. | Choose **+ → X → Desktop → External Display**. Pair a browser on the same trusted Wi-Fi. |
| **[Write a Python app](GUIDE.md#python)** | **[Run it in FlipCTL](frontend/sample.fap.py)** |
| ![Python editor on the Switch desktop](media/editor.png) | ![Pocket counter in FlipCTL](media/demo.png) |
| Open **Desktop → On Switch → Python** and change the starting count. | Choose **Run on Flipper** and try **Add** or **Reset**. |

<sub>Interface screenshots from ARM64 test sessions. The Python example is from 0.6.</sub>

Browse [FlopaStore](https://aifadetri.github.io/FlopaStore/), send a script with [flopaDrop](GUIDE.md#flopadrop), or connect from a laptop with [SSH and SFTP](GUIDE.md#ssh-and-sftp). The [Wi-Fi Monitor](GUIDE.md#wi-fi-monitor) in 0.17 shows link statistics and receive activity on standard installations.

### New in 0.18.4 · Device setup shortcut

The **Device setup** banner disappears from both controls pages once you finish setup or choose **B · Later**. Press **+**, then **R** to [reopen setup](GUIDE.md#device-setup) whenever you need it.

<img src="media/controls184.png" alt="Controls menu showing the full dolphin illustration after setup" width="640">

### Read-only GPT report in 0.18.3

If Device setup stopped at **SD1 Shared or unknown GPT layout**, leave the card intact. On the first **+ → R** screen, tap **GPT report** or press **X**. Enter your existing sudo password on the Switch and tap **READ**. You can [share a photo of the result](GUIDE.md#read-only-gpt-report) without retrying expansion or rebooting.

<img src="media/gpt-report183.png" alt="Read-only GPT report showing an example EFI System partition and a Microsoft data partition" width="640">

<sub>Example from an ARM64 VM. The highlighted row explains why recovery stopped on this simulated card.</sub>

### Backup GPT recovery in 0.18.2

If Device setup reported **SD1 GPT signature detected**, the wizard can now check for a leftover backup GPT on a dedicated flopaNX card. [Read the recovery steps](GUIDE.md#backup-gpt-recovery) before confirming. Back up the entire card first. If another partition could still be in use, recovery stops.

| Review before applying | Recovery refused on a shared layout |
|:---:|:---:|
| ![Separate confirmation for backup GPT recovery](media/gpt-review182.png) | ![Setup stops when an old partition begins outside the image](media/gpt-stop182.png) |

### Device diagnostics and recovery

Open **HOME → Settings → System → Device diagnostics** to check Wi-Fi, Bluetooth and Linux storage. The [diagnostics screen](GUIDE.md#device-diagnostics-from-0181) shows the last radio request and the storage setup result. If Linux needs another restart to recognize the larger partition, the wizard tells you when to reboot.

| Device diagnostics | Recovery after a delayed resize |
|:---:|:---:|
| ![NetworkManager and simulated Bluetooth checks](media/diagnostics181.png) | ![One more restart to finish ext4 expansion](media/restart181.png) |

### Device setup

Set a sudo password on the Switch and expand Linux to use the remaining space on a dedicated flopaNX microSD. Choose either option or both. The wizard opens on first launch after updating. To return, press **+**, then **R**.

| Choose what to change | After restarting into flopaNX |
|:---:|:---:|
| ![Setup on a virtual SD card](media/device-setup18.png) | ![Verified sudo access and expanded Linux partition](media/device-ready18.png) |

**Experimental on hardware.** These screenshots come from ARM64 test sessions with virtual cards and simulated radios. Back up your files, plug in power and [read the requirements](GUIDE.md#device-setup) before confirming. **B** skips setup. A panel rollback preserves the new storage size and account settings.

## Switch versions

1. Save your work and connect to Wi-Fi. Switching versions closes terminal, desktop and SSH sessions.
2. Press **+ → Updates**, then **Y** to refresh. Choose **0.18.4** for the current panel.
3. Press **A** to review and **A** again to install. Leave Wi-Fi connected for the first FlipCTL 24 download.

To roll back, choose an earlier version in the same menu. [Update guide](GUIDE.md#switch-versions) · [Version history](VERSIONS.md) · [Verify downloads](VERIFY.md)

## Tried it on your Switch?

[Share a hardware result or report a bug](https://github.com/aifadetri/flopaNX/issues/new?template=hardware.yml). Successful boots help too, especially on V1, V2 and OLED. Please include the model, panel version and whether the controls worked.

[How it works](GUIDE.md#under-the-hood) · [FlipCTL build and credits](motion/) · [Artwork and fonts](pixels/) · [Image sources](image/#image-format-and-sources)

---

Independent community project by [@aifadetri](https://github.com/aifadetri). Unaffiliated with Nintendo and Flipper Devices.
