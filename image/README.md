# Install flopaNX on a new microSD

[Back to flopaNX](../README.md) · [Already on 0.7 or later? Update on the console](../GUIDE.md#switch-versions) · [Checksums](#verification)

Start with a first-generation Nintendo Switch that already boots Linux through Hekate. The builder creates the complete **0.7** disk image on your computer. After first boot, use Wi-Fi to install panel **0.18.3**.

> [!WARNING]
> Use a separate **16 GB or larger microSD**. Flashing erases the entire target, including emuMMC. Back it up and keep your usual Switch card separate.

## 1. Download one ZIP

Choose the processor of the **computer** you are using. Intel and AMD PCs use x64. Allow **20 GB free** in your home directory and about **2.6 GB of downloads**. You can build the image with the card disconnected.

| Computer | Download | Launch |
|---|---|---|
| Mac with Apple silicon | [macOS ARM64](https://github.com/aifadetri/flopaNX/releases/download/image-v0.7/flopaNX-0.7-macOS-arm64.zip) | `Build flopaNX.command` |
| Intel Mac | [macOS x64](https://github.com/aifadetri/flopaNX/releases/download/image-v0.7/flopaNX-0.7-macOS-x64.zip) | `Build flopaNX.command` |
| Windows | [x64](https://github.com/aifadetri/flopaNX/releases/download/image-v0.7/flopaNX-0.7-Windows-x64.zip) · [ARM64](https://github.com/aifadetri/flopaNX/releases/download/image-v0.7/flopaNX-0.7-Windows-arm64.zip) | `flopaNX-Image.exe` |
| Linux | [x64](https://github.com/aifadetri/flopaNX/releases/download/image-v0.7/flopaNX-0.7-Linux-x64.zip) · [ARM64](https://github.com/aifadetri/flopaNX/releases/download/image-v0.7/flopaNX-0.7-Linux-arm64.zip) | `./flopaNX-Image` |

[All downloads and signed checksums](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7) · [Verify the ZIP](#verification)

## 2. Build the image

1. Extract the ZIP, then run the file in the **Launch** column. The builder needs no administrator access. The binaries have no Apple notarization or Windows publisher certificate. If your OS blocks a download, use the [source build](#source-build).
2. Wait for **SHA-256 verified**. If the download stops, launch the same builder again to resume.
3. Locate `Downloads/flopaNX-0.7/flopaNX-0.7.img` in your home directory. Only this finished file can be flashed. The ZIP, `.fnx` and `.nx` files serve other purposes.

## 3. Write the card

1. Select the **.img** in [balenaEtcher](https://etcher.balena.io/). Double-check the target card and wait for writing and validation. Decline any prompt to format the Linux partition.
2. Eject the card, insert it into the powered-off Switch and start Hekate. Allow autoboot or select **More Configs → flopaNX**. Skip manual partitioning and **Flash Linux**.

## First boot

1. Let the system initialize its local keys. Press **+**, tap **Wi-Fi** and join a trusted network.
2. Open **+ → Updates**. On the original FlipCTL 862 you can also use **Settings → Update FlipperOS**. Press **Y** to refresh the list.
3. Choose **0.18.3**. Press **A** to review and **A** again to install. Leave Wi-Fi connected while the new panel downloads FlipCTL 24 on its first launch.
4. Follow [Device setup](../GUIDE.md#device-setup) for optional sudo access and expansion. Back up first. Press **B** to skip.
5. Open **+ → Catalog** or [try the included Python sample](../GUIDE.md#python). Shut down fully before removing the card.

**Only older versions appear?** Check the connection, wait a minute and refresh with **Y**. The picker can display cached versions when GitHub is unavailable. If FlipCTL 24 cannot be downloaded, the panel can fall back to 862.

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
