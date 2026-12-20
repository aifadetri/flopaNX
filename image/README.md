# flopaNX Image · 0.7

Build a complete, flashable card image for a first-generation Nintendo Switch already able to launch Linux via Hekate. This is a separate download from the frontend OTA packages.

[Download the image builder for your computer](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7)

## Quick start

1. Allow 20 GB on the computer and use a separate microSD of at least 16 GB. The card does not need to be attached while the file is being built.
2. Extract **one** ZIP from the release. On Apple silicon choose macOS ARM64. On Intel or AMD computers choose x64.
3. On macOS open **Build flopaNX.command**. On Windows run **flopaNX-Image.exe**. On Linux run `./flopaNX-Image`. If your OS blocks a download, use the source build below. The binaries have no Apple notarization or Windows publisher certificate.
4. Wait for the final **SHA-256 verified** message. Allow about 2.6 GB of downloads plus several minutes for image assembly. Interrupted downloads resume on the next run. By default the result is in **Downloads/flopaNX-0.7/flopaNX-0.7.img** under your home folder.
5. Back up your files. **Flashing will erase every partition on the target, including emuMMC.** Keep your usual Switch card separate. In [balenaEtcher](https://etcher.balena.io/) select the **.img**, double-check the target card and wait for writing and validation. Decline any prompt to format the Linux partition.
6. Safely eject the card, insert it into the fully powered-off console and start Hekate. Allow autoboot or select **More Configs → flopaNX**. There is no separate partitioning or Flash Linux step.
7. Give the first boot time to initialize local keys. Press **+** for Wi-Fi, catalog, desktop and shutdown. Apps from the catalog require a network connection. Shut down completely before removing the card.

**Testing status** · The image uses Hekate 6.5.6, Switchroot L4T 5.1.2 and FlipCTL 862. It has passed FAT32 and ext4 checks, boot file CRC checks and two first-boot tests on ARM64 snapshots with a test kernel and virtual display. The snapshots initialized distinct local keys and switched from 0.7 to 0.6 and back. Physical Hekate boot of this exact image, Joy-Con behavior on other models and dock support still need testing. It uses automatic desktop login, so protect the card and install only trusted apps.

## Verification

The full raw image is **14,361,296,896 bytes**. Its SHA-256 digest is

```text
54982ff00f9215aa7aea9b2299adbb8daeabae204b5b7545c2eed19b76f7e7cf
```

Check the finished file against **IMAGE.sha256** in its directory. On macOS or Linux use `shasum -a 256 -c IMAGE.sha256`. On Windows use `Get-FileHash .\flopaNX-0.7.img -Algorithm SHA256` in PowerShell.

To verify a downloader before running it, get SHA256SUMS and SHA256SUMS.sig from the **image-v0.7** release and use a trusted copy of [release.pem](../updater/release.pem). See [the key fingerprint](../VERIFY.md). With OpenSSL 3 or later run the following command and check the ZIP's SHA-256 against its matching line in the signed list.

```sh
openssl pkeyutl -verify -pubin -inkey release.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
```

## Source build

Use the Go version in [go.mod](go.mod). From this directory run

```sh
go mod download
go mod verify
go test ./...
go run .
```

Use `-dir /path/to/folder` for another output directory or `-offline` to use already downloaded files. The app creates regular files only and never flashes media. Keep the output on a filesystem that supports files larger than 4 GB. Remove **cache** after successful verification if you need the space. The builder will verify an existing image rather than overwrite it.

## Image format and sources

The program downloads [Switchroot](https://download.switchroot.org/ubuntu-noble/) and [Hekate](https://github.com/CTCaer/hekate/releases/tag/v6.5.6) directly from their publishers. The accompanying .fnx file supplies the flopaNX changes. It is not a standalone image. The [manifest](assets.json) pins sizes and SHA-256 values for complete inputs and each 8 MiB chunk.

The builder reconstructs the MBR, FAT32 boot volume and ext4 root volume locally. Each MiB of the gzip-compressed FNX7IMG1 stream starts with 256 byte tags identifying zero, upstream or literal 4 KiB blocks. Boot files at the offsets in [refs.json](refs.json) are restored from the upstream archives. The final disk hash is checked before the temporary file gets its .img name. For a full integration test, set FLOPANX_TEST_DIR to a directory with a verified master image and the populated cache, and run `go test -timeout 25m -v -count=1 .`.

The original [FlipCTL source](https://github.com/flipperdevices/flipctl-slint/tree/a8efa4a2ab1607baaf0c097d92298a5f65e96ddf) is from ospack 862. The image includes its MIT notice. Other package notices are available under /usr/share/doc and /opt/flopa/usr/share/doc. The [Debian packages added for the desktop and Python](packages.sha256) are identified by version and hash. Corresponding sources are available from the [Debian source archive](https://sources.debian.org/) and [Debian snapshot service](https://snapshot.debian.org/). Go dependency notices ship with the downloader.

The image includes no Nintendo operating system, console keys or games. This is an unofficial community project.
