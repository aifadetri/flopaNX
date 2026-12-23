<div align="center">

# flopaNX

**Run Flipper One’s FlipCTL interface on a Nintendo Switch**

[Install on a new card](image/) · [Update to 0.17](#switch-versions) · [User guide](GUIDE.md) · [Report a result](https://github.com/aifadetri/flopaNX/issues/new?template=hardware.yml)

<img src="media/hero.png" width="100%" alt="flopaNX with the orange Wi-Fi Scanner dolphin on a yellow Switch Lite">

<sub><a href="media/hardware.jpg">Real Switch Lite photo</a> · Composite above uses a <a href="media/scanner-dolphin.png">Wi-Fi Scanner screenshot</a> from a flopaNX ARM64 simulation · <a href="https://www.nintendo.com/jp/hardware/switch/lite/">Console render by Nintendo</a></sub>

</div>

flopaNX runs the original **FlipCTL 24** executable on [Switchroot Linux](https://wiki.switchroot.org/wiki). Use the D-pad and touchscreen to launch apps, edit a Python script on the Switch, or open a separate Linux desktop in your laptop’s browser while FlipCTL stays on the handheld.

**Experimental community port.** You need a first-generation Switch that can already boot Linux through Hekate. Apps use the hardware available on the Switch. flopaNX does not emulate Flipper One peripherals or replace the console’s system software.

## Install flopaNX

| Starting point | Next step |
|---|---|
| **New microSD** | [Download the builder for macOS, Windows or Linux](image/). Build the **0.7** image, flash it, then update to **0.17** over Wi-Fi. |
| **Already on 0.7 or later** | [Update on the console](#switch-versions). Keep your existing card. |
| **Still on 0.6** | [Install the 0.7 launcher once](https://github.com/aifadetri/flopaNX/releases/tag/v0.7), then use Updates. |

> [!WARNING]
> Use a **separate 16 GB or larger microSD**. Writing the image erases every partition on the target, including emuMMC. Back up the card and double-check the target before flashing.

**Why two versions?** The card builder creates the Linux system with panel **0.7**. The [0.17 release](https://github.com/aifadetri/flopaNX/releases/tag/v0.17) updates the panel. Only the finished `.img` goes into your flashing tool.

## On the console

<table>
<tr>
<td width="55%"><img src="media/hardware.jpg" alt="Photo of a Switch Lite running FlipCTL Wi-Fi Scanner"></td>
<td>

**Switch Lite · real hardware**

Wi-Fi Scanner displaying a WPS warning. The [0.17 update](VERSIONS.md#test-notes) was also verified on a Switch Lite after a reboot.

**V1, V2 and OLED** still need boot and Joy-Con testing. Dock support is unverified. Switch 2 is outside the scope of this project.

</td>
</tr>
</table>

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

## Switch versions

1. Save your work and connect to Wi-Fi. Switching versions closes terminal, desktop and SSH sessions.
2. Press **+ → Updates**, then **Y** to refresh. Choose **0.17** for the current panel.
3. Press **A** to review and **A** again to install. Leave Wi-Fi connected for the first FlipCTL 24 download.

To roll back, choose an earlier version in the same menu. [Update guide](GUIDE.md#switch-versions) · [Version history](VERSIONS.md) · [Verify downloads](VERIFY.md)

## Tried it on your Switch?

[Share a hardware result or report a bug](https://github.com/aifadetri/flopaNX/issues/new?template=hardware.yml). Successful boots help too, especially on V1, V2 and OLED. Please include the model, panel version and whether the controls worked.

[How it works](GUIDE.md#under-the-hood) · [FlipCTL build and credits](motion/) · [Artwork and fonts](pixels/) · [Image sources](image/#image-format-and-sources)

---

Independent community project by [@aifadetri](https://github.com/aifadetri). Unaffiliated with Nintendo and Flipper Devices.
