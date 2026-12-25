# flopaNX Owner · Windows and Linux

Set the first sudo password for the local `flopa` account on your own flopaNX microSD. This optional tool uses the existing first-boot job from the Mac installer. The Linux account will change on the Switch at next boot. It cannot reset a password. For an enrolled account, use **Terminal > Admin > Change password**.

## Before you start

- Use the stock flopaNX 0.7 card layout and boot files, with panel 0.15 or later. Keep your current panel version.
- Back up your card, close all apps, shut the Switch down fully and insert the microSD into a card reader. Decline any prompt to format, initialize or repair the card.
- Extract the entire ZIP to a folder on your computer. Leave both binaries beside the launcher. Use a private local terminal. No Python, OpenSSL, network or separate Go installation is needed to run it.
- Automatic login stays enabled. Keep the device, card and update file private. Close remote sessions before entering passwords.

## Windows 10/11 · x64 or ARM64

Check that **FLOPAOS** has a drive letter in Explorer. Open the extracted folder and double-click **Setup.cmd**. To verify the card without writing, run `.\Setup.cmd --check` from PowerShell in this folder. Windows PowerShell and the built-in Storage module are used to read disk information. The binaries are unsigned.

## Linux · x86_64 or aarch64

Open the **FLOPAOS** FAT32 partition in your file manager. Use a normal desktop user with write access to this mount. The tool requires a current util-linux `lsblk` with udev and a writable vfat mount. In a terminal, change into the extracted folder and run

```sh
chmod +x flopaNX-Owner-*
sh Setup.sh --check
sh Setup.sh
```

## Confirm and boot

1. Check the displayed disk and path. Enter **YES** only for your own flopaNX card. Any other input cancels.
2. Enter a new, unique password twice. The prompt hides input. Use 12–64 printable ASCII characters without leading or trailing spaces.
3. Wait for **Update verified**. Safely eject the entire card from the OS, including any mounted Linux partitions. Return the card to the powered-off Switch and boot flopaNX through Hekate.
4. After Linux finishes starting, open **+ > Terminal > Admin > Check sudo** and enter your password. Verification on the computer only confirms the file was staged.

## If detection fails

Disconnect duplicate cards. Confirm the original 1 GiB FAT32 boot volume has the label FLOPAOS, is writable and has at least 1 MiB free. Both original MBR partitions must be visible to the OS. Use another card reader if necessary. Never format the Linux partition. A pending update must finish before running this tool. If the check still fails, report the OS and exact error without sending passwords, serial numbers or the update file.

The only update written is `switchroot/ubuntu-noble/update.tar.gz`. It contains a salted password hash and a one-time job for the stock locked account. To cancel before the first boot, delete only this file if you just staged it with the owner tool. After enrollment, changing panel versions leaves the account settings intact.

## Building from the repository

From `owner/portable`, run `python3 -I -B build.py /path/to/output` with Python 3.11+ and the Go version in go.mod. The builder imports the original boot job from `../setup.py`, tests it and cross-compiles both ZIPs. To test locally on macOS or Linux, run `go generate` then `go test ./...`. See NOTICES.txt in each ZIP for third-party licenses.
