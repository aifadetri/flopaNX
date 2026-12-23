# Owner setup for flopaNX

This optional Mac utility enables password-protected sudo for the local Ubuntu account `flopa` on a stock flopaNX card. The normal OTA updates the terminal only. Skip this step if you already have sudo access or want to keep the default locked account.

## First setup

1. Install **0.15** from **+ → Updates**. Back up your card, close all apps and shut down the Switch. Use a card reader to connect the FLOPAOS card to a Mac.
2. Get [flopaNX-Owner-Mac.zip](https://github.com/aifadetri/flopaNX/releases/download/v0.15/flopaNX-Owner-Mac.zip) and verify it against the release's signed [checksums](https://github.com/aifadetri/flopaNX/blob/v0.15/VERIFY.md). The utility uses the system Python 3 from Xcode command line tools and Homebrew OpenSSL 3. If missing, install them with `xcode-select --install` and `brew install openssl@3`.
3. Extract the ZIP and open **Setup.command** in a private local Terminal. Check the target. Type **YES**, then enter a new, unique password twice. The prompt hides input. Choose 12–64 printable ASCII characters without leading or trailing spaces. Keep it in your password manager.
4. Wait for verification and ejection. Boot flopaNX normally via Hekate. Give Linux time to finish loading. Open **+ → Terminal → Admin → Check sudo** and enter the same password. Use **Change password** to replace it later with the standard Ubuntu password tool. The current password is required.

## What changes

The Mac writes one small Switchroot update to the FAT boot volume. It refuses to overwrite a pending update. The archive contains a salted password hash, so keep the card private and never distribute the generated update. Switchroot normally removes the archive after extraction.

The one-time boot job accepts only the stock locked account with UID 1000, home /home/flopa and no sudo membership. It sets the chosen password, adds flopa to the [Ubuntu sudo group](https://ubuntu.com/server/docs/how-to/security/user-management/) and removes its own files. It leaves root, sudoers and the guest account unchanged. It installs no network service. Running setup again cannot reset an existing password.

Local automatic login stays enabled. Anyone with the console, an approved browser session or software running as flopa can access that user's session. Close external desktops and untrusted software before entering credentials. Use only software you trust. This feature does not lock the screen or encrypt your files.

## Undo

Before first boot, remove only the newly generated `switchroot/ubuntu-noble/update.tar.gz` from the card. After enrollment, changing OTA versions leaves the Linux account intact. To relinquish administrative rights, run `sudo gpasswd -d flopa sudo` from the host terminal and reboot. This leaves the password set and removes the only stock sudo user. The one-time setup cannot re-enroll that account. Keep a backup.

Tested on disposable ARM64 system snapshots. Physical Switch boot and SD write testing are pending.
