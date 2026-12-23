# FlipCTL 24 on flopaNX

The [0.13 updater](https://github.com/aifadetri/flopaNX/releases/tag/v0.13) installs a signed frontend. On first launch the frontend downloads a 6.24 MB gzip of the original [ARM64 FlipCTL executable](https://github.com/flipperdevices/flipctl/tree/ceb82ca910dfde87e036ad14f31a4ff5ef318909). The signed panel pins both compressed and uncompressed SHA-256 digests. It verifies the local file on every start. The executable is unchanged, with SHA-256:

`e71048f42c55963a38f2db53c0f06e6daf217872cdfa6a30355be527ff2ff7ba`

The cached copy lives in `~/.local/share/flopanx-updates/flipctl-24/`. [engine.py](engine.py) starts it as the desktop user using Bubblewrap. It mounts the Flipper guest read-only except for the user's home, supplies a separate runtime directory and uses a loopback-only panel endpoint on port 8898. The guest application folder is shared. The profile adapter supplies the Desktop label expected by FlipCTL on a non-Btrfs root and removes itself from the environment of launched apps. The original 862 service stays available on 8899 for rollback.

The animated computer, app switcher and menu icons come from FlipCTL. [scene.py](scene.py) renders a separate aquarium using the native parallax engine and assets from [Flipper One MCU 0.2.0](https://github.com/flipperdevices/flipperone-mcu-firmware/tree/0.2.0). It runs on Linux after login. This is a display simulation. It does not write a microcontroller or modify Hekate.

## USB discovery

FlipCTL 24 sees the host sysfs read-only. [usbview.py](usbview.py) refreshes the bus symlinks every half second for the lifetime of that FlipCTL process, including interfaces under external hubs. Device attributes come from the live Linux device tree under /sys/devices. On a system with Wi-Fi, the scanner compatibility link uses 2-1.1 only when that address is free. A real device always takes priority. Unplugging it restores the alias. This can temporarily limit Wi-Fi Scanner on a hub using that address.

The adapter does not expose raw USB device nodes or /dev/kmsg. The device class, interfaces, link speed and VID/PID depend on enumeration by the host. A cable e-marker or USB PD contract is visible only if the controller and kernel export the corresponding attributes.

## Rebuilding the unsigned panel sources

Use Python 3, Clang and ld.lld, with an upstream MCU source checkout at tag 0.2.0. From the repository root run

```sh
python3 motion/build.py /path/to/flipperone-mcu-firmware /tmp/nx-resources
curl -fL https://github.com/aifadetri/flopaDrop/releases/download/v0.1.0/flopaDrop.fap.py -o /tmp/nx-resources/flopaDrop.fap.py
curl -fL https://github.com/aifadetri/FlopaStore/releases/download/v0.3.0/FlopaStore.fap.py -o /tmp/nx-resources/FlopaStore.fap.py
curl -fL https://raw.githubusercontent.com/flipperdevices/flipctl-apps/916fa35ad3f2c59b27456ca4c8cd18a56370559e/apps/USB/usb-analyzer.fap.py -o /tmp/nx-resources/usb-analyzer.fap.py
# Also provide xvfb.deb and sshd.xz as described in ../VERIFY.md.
python3 motion/pack.py /tmp/nx-resources > /tmp/nx-sources.json
```

The packer verifies SHA-256 digests for flopaDrop 0.1.0, FlopaStore 0.3.0 and the unmodified USB Analyzer and embeds them in pyapps.py. The first two go under Apps/Local and the analyzer goes under Apps/USB before FlipCTL starts. The packer inlines the Python modules and HOME controls, the ARM64 scene renderer, the profile adapter and the sprites, [pixel UI](../pixels/) and release browser into the panel before signing. The files in frontend/ are source inputs. Deployment requires the signed release. The upstream overlay digest is recorded in [the build manifest](flipctl-24.json). See [credits and licenses](NOTICE.md).

## Recovery

If **+** shows **862 (fallback)**, check Wi-Fi, available storage and the system clock. Return to **+ → Updates** and reinstall 0.13. To return to the original interface choose 0.7. Existing downloads and scripts stay on the card. Save open work before switching versions.
