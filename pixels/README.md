# flopaNX handheld graphics

The five WebP sheets are derived from the flopaNX concept art generated for this project. The display selects illustration regions from the sheets. Network names, apps, keyboard input, battery state and download progress come from the running system. On a device without a battery reading the gauge stays hidden.

The pixel typeface is [Born2bSportyV2-FlipCTL](https://github.com/flipperdevices/flipctl/tree/ceb82ca910dfde87e036ad14f31a4ff5ef318909/third_party/flipctl-fonts/Born2bSportyV2-FlipCTL), a Flipper Devices adaptation of JapanYoshi's public-domain font. The [license](LICENSE) is included. Long text and non-ASCII labels use DejaVu Sans for legibility.

The [panel packer](../motion/pack.py) embeds the sheets, font, rendering helpers and update reader in the signed panel. It uses the 0.7 launcher's per-session temporary directory. The reader only displays text from GitHub Releases. Only entries from the signed catalog can be installed.
