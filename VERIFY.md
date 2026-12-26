# Verifying flopaNX releases

The [public verification key](updater/release.pem) is the same one installed with the 0.7 launcher. Its SHA-256 fingerprint over the DER-encoded public key is shown below.

`284a091c4a5d51c575a321fd7ee4bfa2de8c100f7ad5c31eb7f73fa75f6a8763`

## Fresh microSD

Use the [image release](https://github.com/aifadetri/flopaNX/releases/tag/image-v0.7) and its own [image verification guide](image/#verification). Its signed checksums cover the computer downloads, the .fnx package and IMAGE.sha256 for the completed disk. Keep the two releases in separate folders.

## Before the first frontend upgrade from 0.6

Use a trusted copy of release.pem. An existing 0.7 installation stores it in /usr/local/share/flopanx/. For a first installation, compare the key fingerprint with a copy obtained independently. A public key downloaded alongside the release cannot establish trust on its own.

Download the [v0.7 frontend release assets](https://github.com/aifadetri/flopaNX/releases/tag/v0.7) into an empty directory and place the trusted key there. With OpenSSL 3 or later, verify the signature before checking the files.

```sh
openssl pkey -pubin -in release.pem -outform DER | shasum -a 256
openssl pkeyutl -verify -pubin -inkey release.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
shasum -a 256 -c SHA256SUMS
```

Continue only if the signature and checksums pass. The 0.6 boot environment applies the first archive with system privileges. Future frontend updates run in the desktop user session.

## Inside the update feed

The picker requests [catalog.nx](https://github.com/aifadetri/flopaNX/releases/latest/download/catalog.nx) and verifies its Ed25519 signature. Each entry specifies a version, release tag, title and SHA-256 digest. The launcher checks the selected package against its catalog entry and independently verifies its signature and version.

Each .nx file begins with a 64-byte signature over the remaining zlib-compressed JSON bytes. The launcher accepts only the expected frontend filenames. It stores downloads under ~/.local/share/flopanx-updates and keeps the bundled versions available offline. A pending launch that fails before its first frame falls back to the previous working version.

## FlipCTL 24

The [0.8 release](https://github.com/aifadetri/flopaNX/releases/tag/v0.8) has its own signed checksum list. Verify its files in a separate directory with the commands above. On first launch the signed panel checks the compressed download, verifies the original executable against the SHA-256 in [engine.py](motion/engine.py) and installs it under the desktop user's data directory. Later starts check the cached binary before launch. The adapters and scene assets are included in the signed panel itself. See [build details and licenses](motion/).

## External Display in 0.14

Verify the [0.14 assets](https://github.com/aifadetri/flopaNX/releases/tag/v0.14) with the signed checksums and the same release key. The catalog retains all 19 previous entries. The display worker runs under the panel user. Its temporary TLS certificate is separate from the OTA key.

The signed panel embeds the unmodified [Ubuntu Noble ARM64 Xvfb package](https://ports.ubuntu.com/ubuntu-ports/pool/universe/x/xorg-server/xvfb_21.1.12-1ubuntu1.9_arm64.deb) as `xvfb.deb`. Its SHA-256 is `15827310fc6f356ba8259b102301f5417264f742a9abf3bd7f3487dc1c5ad42c`. The build checked the Ubuntu archive InRelease signature and the package index digest. The packer checks the pinned package digest. On demand the worker extracts it into the private session folder, starts Xvfb with local X authorization and TCP disabled, then discards the folder on exit. Copyright notices are in the package and NOTICES.zip. [Ubuntu source package](https://launchpad.net/ubuntu/+source/xorg-server/2:21.1.12-1ubuntu1.9).

## Pixel interface and release notes

Verify the [0.13 assets](https://github.com/aifadetri/flopaNX/releases/tag/v0.13) in a separate directory using the same public key and OpenSSL commands above. The new signed catalog retains previous versions and their original checksums. The 0.13 panel includes FlopaStore 0.2.0, USB Analyzer, flopaDrop 0.1.0, artwork, update picker and cached release note reader. It reuses the 0.8 FlipCTL 24 download if needed.

Release descriptions are untrusted plain text obtained independently of the signed catalog. Only a matching version tag is shown. Images and embedded links are skipped. The cache file is ~/.local/share/flopanx-updates/release-notes.json. A missing or unavailable GitHub API does not prevent verified local installs. Early builds without a matching release have local descriptions.

## Owner setup for Windows and Linux

Download one ZIP and both checksum files from the [owner kit release](https://github.com/aifadetri/flopaNX/releases/tag/owner-v1.0) into a separate directory. Use a trusted copy of `release.pem` as described above. Verify the signature with OpenSSL 3 or later before comparing the ZIP hash.

```sh
openssl pkeyutl -verify -pubin -inkey release.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
```

On Linux run `sha256sum flopaNX-Owner-Linux.zip`. On Windows run `Get-FileHash .\flopaNX-Owner-Windows.zip -Algorithm SHA256` in PowerShell. Compare the full digest against the matching line in the verified SHA256SUMS. The detached signature covers the checksum list. The Windows executables do not carry an Authenticode signature.

## Owner setup in 0.15

Download the [0.15 assets](https://github.com/aifadetri/flopaNX/releases/tag/v0.15) to their own directory. Verify SHA256SUMS.sig with the trusted public key and OpenSSL 3 as above. The checksum list covers flopaNX-Owner-Mac.zip. If you only downloaded the Mac kit and both checksum files, verify the signature first, then run `grep '  flopaNX-Owner-Mac.zip$' SHA256SUMS | shasum -a 256 -c -`. Confirm that the ZIP shows OK.

The Mac creates a separate, personalized Switchroot update locally. It contains a password hash. Keep it private. The public signed OTA package never contains account credentials or the owner installer.

## SSH in 0.16

Verify [the 0.16 assets](https://github.com/aifadetri/flopaNX/releases/tag/v0.16) with the same public key. The panel includes the unchanged ARM64 `usr/sbin/sshd` from Ubuntu noble-security `openssh-server` 1:9.6p1-3ubuntu13.20. See the OpenSSH copyright file in NOTICES.zip. We verified the Ubuntu archive InRelease signature with the system Ubuntu archive keyring, then the main binary-arm64 index and the package SHA-256. To prepare the packer input, use the following commands in an empty build folder on Linux.

```sh
curl -fL https://ports.ubuntu.com/ubuntu-ports/pool/main/o/openssh/openssh-server_9.6p1-3ubuntu13.20_arm64.deb -o server.deb
echo 'b92ea0f51fdd8c8f2bd52f72d22d01d0bcc7d582fc56bb0ede0af55a65a7f6d3  server.deb' | sha256sum -c -
dpkg-deb -x server.deb unpacked
echo '092b9a55c07b9f8c3b089e0461d00d375e8f8dac4ac7754e2363361a3b7846b0  unpacked/usr/sbin/sshd' | sha256sum -c -
xz -9c unpacked/usr/sbin/sshd > /tmp/nx-resources/sshd.xz
```

The signed panel validates the binary before each launch. The listener binds to the private Wi-Fi IPv4 address after local approval and passes each accepted connection to OpenSSH in inetd mode. Each session uses its own temporary file with one approved Ed25519 public key. The host identity stays in `~/.local/share/flopanx-ssh`. The app has no password prompt. Stopping closes the listener and current SSH connections. Files and commands already executed remain on the host. The server updates with the panel, independently of system package upgrades.

## Wi-Fi Monitor · 0.17

Use the [0.17 assets](https://github.com/aifadetri/flopaNX/releases/tag/v0.17) and the existing public key. From a clean directory containing the five assets, verify the signature before checking the files.

```sh
openssl pkeyutl -verify -pubin -inkey /usr/local/share/flopanx/release.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
sha256sum -c SHA256SUMS
```

The signed 0.17 panel adds the monitor screen and terminal integration. The catalog retains all 22 earlier entries. The embedded third-party packages and notices are unchanged from 0.16. No kernel module, owner helper, access point configuration or privileged installation script is distributed with this release.

## Device setup in 0.18

The regular signed panel contains the [wizard](pixels/setup_view.py), [staging code](owner/device.py), existing [owner job](owner/setup.py) and [expansion job](owner/expand.py). The OTA catalog and the public package contain no password. The wizard runs as the local desktop user. It requests a normal UDisks mount of the boot partition belonging to the current SD root. It checks the stock initramfs digest and refuses a pending update. Closing the wizard before confirmation does not stage a job.

Once confirmed, the panel generates a private Switchroot update at `switchroot/ubuntu-noble/update.tar.gz` on FLOPAOS. If you request sudo, this file contains a salted password hash. Keep the card and the update private and close remote sessions before typing. Treat every application running under the auto-login account as trusted. Physical access to the boot card allows system changes.

Switchroot extracts the local update at boot. The owner service enrolls only the stock locked account. The separate storage service checks the running SD root, MBR, partition starts, FAT label and ext4 identity before extending the last partition via libfdisk. It retains a root-only copy of the previous sector zero at `/var/lib/flopanx-mbr.before`. This is diagnostic information. Restoring an old partition table over a grown filesystem can destroy data. Keep an independent backup.

The service updates the kernel size with resizepart, runs resize2fs and compares the ext4 block count with the target. Each job removes its service files on completion. The first-boot process does not install a permanent privileged daemon. To run the card-free regression suite use `python3 -B -m unittest discover -s tests` from the repository root.

## Recovery and radio controls in 0.18.1

When the new partition table passes verification but the kernel still reports the old size, the worker stays enabled for one additional boot. That pass requires the target partition size before it can resize ext4. The device report reads a short stage message from `/var/lib/flopanx-expansion.log`. The sector backup remains private.

The [radio controls](pixels/radios.py) use the local session's NetworkManager, BlueZ and rfkill permissions. No sudo password is needed to open diagnostics.

## Read-only GPT report

The [report reader](owner/gpt_report.py) checks the running root through sysfs and matches its parent SD block device against the device node. It uses two fixed-range reads through sudo and GNU dd, covering sectors 0–33 and the last 33 sectors. It never uses partition data to choose a read offset. No output file or shell is involved. The current password goes to sudo over stdin. The report does not save credentials or upload metadata.

For conventional GPTs the reader verifies the header CRC, table CRC and sector bounds before displaying entries. It prefers the backup table for diagnosing a residual signature. It shows the partition type and omits the unique IDs and names. The [tests](tests/test_gpt_report.py) use synthetic sectors. The existing recovery gate still runs independently during any separately authorized expansion.

## Backup GPT recovery

The 0.18.2 [wizard](pixels/setup_view.py) offers a separate confirmation after a GPT report. The report alone cannot authorize a disk write. The [one-shot worker](owner/expand.py) rechecks the running root, card geometry, stock sector zero digest, FAT label and ext4 identity. It requires a blank primary GPT area and validates the backup header and entry array against the [UEFI GPT format](https://uefi.org/sites/default/files/resources/UEFI_Spec_2_6_Errata_B.pdf#page=189). The supported layout has 512-byte sectors and 128 entries of 128 bytes each. Reads use fixed offsets and sizes.

The backup table must be empty or contain at most one Linux filesystem or Microsoft basic data entry starting before the stock Linux partition, with an optional Microsoft reserved entry entirely before the Linux partition. Unknown types, overlapping entries, separate surviving volumes and bad checksums stop the operation. These tests cannot prove the remaining space has no valuable files. Keep an independent full backup.

Before growth, the worker saves the MBR and last 33 sectors to root-only files in `/var/lib/flopanx-mbr.before` and `/var/lib/flopanx-gpt.before`. It rechecks the metadata, clears the eight-byte signature in the last sector and verifies the read-back before growing Linux. Never restore old partition metadata over the expanded filesystem.
