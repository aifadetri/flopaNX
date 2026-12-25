# Owner setup for flopaNX

This optional utility enables password-protected sudo for the local Ubuntu account `flopa` on a stock flopaNX card. On **0.18**, use [Device setup](../GUIDE.md#device-setup) on the console or use the offline kits below. Skip this step if you already have sudo access or want to keep the default locked account.

## Choose your computer

**For flopaNX panel 0.15 or later on the stock 0.7 card layout.** Keep your installed panel. The on-screen setup hint in 0.17 still mentions a Mac. Windows and Linux kits are now available for testing.

Back up the card, shut down the Switch completely and insert the microSD into a card reader on your computer. Decline all format prompts. Extract the entire ZIP to the computer.

| Computer | Download | Check card without writing | Run setup |
|---|---|---|---|
| Windows 10/11 | [Windows ZIP](https://github.com/aifadetri/flopaNX/releases/download/owner-v1.0/flopaNX-Owner-Windows.zip) | `.\Setup.cmd --check` in PowerShell | Double-click `Setup.cmd` |
| Linux | [Linux ZIP](https://github.com/aifadetri/flopaNX/releases/download/owner-v1.0/flopaNX-Owner-Linux.zip) | `sh Setup.sh --check` | `sh Setup.sh` |
| macOS | [Mac ZIP from 0.15](https://github.com/aifadetri/flopaNX/releases/download/v0.15/flopaNX-Owner-Mac.zip) | See the Mac instructions | `Setup.command` |

On Windows, check that **FLOPAOS** has a drive letter. On Linux, open **FLOPAOS** in your file manager. If necessary, run `chmod +x flopaNX-Owner-*` in the extracted folder before using the launcher.

Confirm the disk shown, type **YES** and enter a new password twice. Wait for **Update verified**, safely eject the card and boot flopaNX. Check **+ → Terminal → Admin → Check sudo**. Automatic login stays on. Keep the card and the generated update private.

[Release notes and signed checksums](https://github.com/aifadetri/flopaNX/releases/tag/owner-v1.0) · [Verify the downloads](../VERIFY.md#owner-setup-for-windows-and-linux)

## Windows and Linux

See the [portable setup instructions](portable/README.md) for the offline Windows and Linux kits, read-only card detection and source builds. Each kit includes x64 and ARM64 binaries. Use the launcher for your computer and safely eject the card yourself after verification.

## Mac setup

1. Use **0.15 or later** from **+ → Updates**. Back up your card, close all apps and shut down the Switch. Use a card reader to connect the FLOPAOS card to a Mac.
2. Get [flopaNX-Owner-Mac.zip](https://github.com/aifadetri/flopaNX/releases/download/v0.15/flopaNX-Owner-Mac.zip) and verify it against the release's signed [checksums](https://github.com/aifadetri/flopaNX/blob/v0.15/VERIFY.md). The utility uses the system Python 3 from Xcode command line tools and Homebrew OpenSSL 3. If missing, install them with `xcode-select --install` and `brew install openssl@3`.
3. Extract the ZIP and open **Setup.command** in a private local Terminal. Check the target. Type **YES**, then enter a new, unique password twice. The prompt hides input. Choose 12–64 printable ASCII characters without leading or trailing spaces. Keep it in your password manager.
4. Wait for verification and ejection. Boot flopaNX normally via Hekate. Give Linux time to finish loading. Open **+ → Terminal → Admin → Check sudo** and enter the same password. Use **Change password** to replace it later with the standard Ubuntu password tool. The current password is required.

## What changes

The utility writes one small Switchroot update to the FAT boot volume. It refuses to overwrite a pending update. The archive contains a salted password hash, so keep the card private and never distribute the generated update. Switchroot normally removes the archive after extraction.

The one-time boot job accepts only the stock locked account with UID 1000, home /home/flopa and no sudo membership. It sets the chosen password, adds flopa to the [Ubuntu sudo group](https://ubuntu.com/server/docs/how-to/security/user-management/) and removes its own files. It leaves root, sudoers and the guest account unchanged. It installs no network service. Running setup again cannot reset an existing password.

Local automatic login stays enabled. Anyone with the console, an approved browser session or software running as flopa can access that user's session. Close external desktops and untrusted software before entering credentials. Use only software you trust. This feature does not lock the screen or encrypt your files.

## Undo

Before first boot, remove only the newly generated `switchroot/ubuntu-noble/update.tar.gz` from the card. After enrollment, changing OTA versions leaves the Linux account intact. To relinquish administrative rights, run `sudo gpasswd -d flopa sudo` from the host terminal and reboot. This leaves the password set and removes the only stock sudo user. The one-time setup cannot re-enroll that account. Keep a backup.

**Test status** · Linux ARM64 passed setup and enrollment on a disposable Ubuntu snapshot with an emulated USB reader. Windows discovery was tested with mock PowerShell storage data. Testing on a physical Windows PC and real cards is still needed.
