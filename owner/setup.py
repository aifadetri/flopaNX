"""Prepare one opt-in Switchroot update on an owner's flopaNX microSD."""

import getpass
import hashlib
import io
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import warnings
from pathlib import Path

VOLUME = Path("/Volumes/FLOPAOS")
BOOT = VOLUME / "switchroot/ubuntu-noble"
INIT = "910209029c4c599b137717e1b575a40ba9161fdc5dfeed04ae6dfb68656d5c20"
UNIT = "etc/systemd/system/flopanx-owner.service"
REQUEST = "etc/flopanx-owner.request"
PROGRAM = "usr/local/sbin/flopanx-owner"
LINK = "etc/systemd/system/multi-user.target.wants/flopanx-owner.service"
SERVICE = b"""[Unit]
Description=Apply local flopaNX owner enrollment once
After=local-fs.target
Before=systemd-user-sessions.service display-manager.service
ConditionPathExists=/etc/flopanx-owner.request

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/flopanx-owner
UMask=0077
PrivateTmp=yes
ProtectHome=read-only
ProtectKernelTunables=yes
ProtectKernelModules=yes
RestrictAddressFamilies=AF_UNIX
"""
APPLY = b"""#!/bin/sh
set -eu
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
request=/etc/flopanx-owner.request
cleanup() {
    rm -f "$request" /etc/systemd/system/multi-user.target.wants/flopanx-owner.service \\
        /etc/systemd/system/flopanx-owner.service /usr/local/sbin/flopanx-owner
}
trap cleanup EXIT
test -f /usr/local/share/flopanx/release.pem
test -x /usr/bin/sudo
test -f "$request" && test ! -L "$request" || exit 1
test "$(stat -c '%u:%a' "$request")" = 0:600
test "$(id -u flopa)" = 1000
test "$(getent passwd flopa | cut -d: -f6)" = /home/flopa
test "$(wc -l < "$request")" -eq 1
grep -Eq '^flopa:[$]6[$][a-zA-Z0-9./]{1,16}[$][a-zA-Z0-9./]{86}$' "$request"
# Accept only the factory locked account. Never reset an existing password.
awk -F: '$1=="flopa" && ($2=="!" || $2=="*" || $2=="!!") { ok=1 } END { exit !ok }' /etc/shadow
getent group sudo >/dev/null
if id -nG flopa | grep -qw sudo; then exit 1; fi
chpasswd -e < "$request"
if ! usermod -aG sudo flopa; then
    usermod -p '!' flopa
    exit 1
fi
echo 'flopaNX owner enrollment completed'
"""


def require(ok, why):
    if not ok:
        raise ValueError(why)


def archive(encoded):
    require(
        re.fullmatch(rb"\$6\$[a-zA-Z0-9./]{1,16}\$[a-zA-Z0-9./]{86}", encoded),
        "Unsupported password format.",
    )
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz", format=tarfile.USTAR_FORMAT) as tar:
        for name, mode, body in (
            (UNIT, 0o644, SERVICE),
            (PROGRAM, 0o700, APPLY),
            (REQUEST, 0o600, b"flopa:" + encoded + b"\n"),
        ):
            member = tarfile.TarInfo(name)
            member.size, member.mode = len(body), mode
            tar.addfile(member, io.BytesIO(body))
        # Enable only after the remaining files have been written.
        link = tarfile.TarInfo(LINK)
        link.type = tarfile.SYMTYPE
        link.linkname = "../flopanx-owner.service"
        tar.addfile(link)
    return output.getvalue()


def info(name):
    return plistlib.loads(
        subprocess.check_output(["/usr/sbin/diskutil", "info", "-plist", str(name)])
    )


def target():
    require(VOLUME.is_mount(), "Connect the FLOPAOS card to this Mac.")
    part = info(VOLUME)
    disk = part["ParentWholeDisk"]
    device = info(disk)
    require(
        not device["Internal"]
        and device["WholeDisk"]
        and part["MountPoint"] == str(VOLUME)
        and part["WritableVolume"]
        and part["DeviceIdentifier"] == disk + "s1"
        and info(disk + "s2")["Content"] == "Linux",
        "Expected a removable flopaNX card.",
    )
    require(
        BOOT.resolve() == BOOT
        and hashlib.sha256((BOOT / "initramfs").read_bytes()).hexdigest() == INIT,
        "Expected the original flopaNX 0.7 boot files.",
    )
    require(
        not any(
            (BOOT / x).exists() for x in ("update.tar.gz", ".reinit", "modules.tar.gz")
        ),
        "Another update is pending. Boot that update first.",
    )
    require(shutil.disk_usage(BOOT).free > 1024 * 1024, "Not enough free space.")
    return disk, part["VolumeUUID"]


def password_hash(secret):
    # The password is passed via stdin only. macOS LibreSSL lacks SHA512-crypt.
    binary = next(
        (
            p
            for p in (
                "/opt/homebrew/opt/openssl@3/bin/openssl",
                "/usr/local/opt/openssl@3/bin/openssl",
            )
            if os.access(p, os.X_OK)
        ),
        None,
    )
    require(binary, "OpenSSL 3 is required. Install with brew install openssl@3.")
    require(
        12 <= len(secret) <= 64
        and secret.isascii()
        and secret.isprintable()
        and secret.strip() == secret,
        "Use 12 to 64 printable ASCII characters without outer spaces.",
    )
    return subprocess.check_output(
        [binary, "passwd", "-6", "-stdin"],
        input=secret.encode("ascii") + b"\n",
        env={"PATH": "/usr/bin:/bin", "OPENSSL_CONF": "/dev/null"},
    ).strip()


def stage(payload, original):
    with tempfile.NamedTemporaryFile(
        dir=BOOT, prefix="owner-", suffix=".part", delete=False
    ) as out:
        path = Path(out.name)
        try:
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
            require(
                path.read_bytes() == payload and target() == original,
                "Card changed during setup.",
            )
            dst = BOOT / "update.tar.gz"
            path.rename(dst)
        finally:
            if path.exists():
                path.unlink()
    subprocess.run(["/bin/sync"], check=True)
    require(
        dst.read_bytes() == payload, "Read-back failed. Check the SD card before boot."
    )


def main():
    warnings.simplefilter("error", getpass.GetPassWarning)
    require(
        sys.stdin.isatty() and sys.stdout.isatty(), "Run in a private local Terminal."
    )
    disk = target()
    print("flopaNX • Enable password-protected sudo for flopa on", VOLUME)
    print(
        "This grants administrator access. Use a unique password. Never share this card or its update file."
    )
    print("Already set a password? Use Terminal > Admin on your Switch instead.")
    if input("Type YES to continue: ").strip() != "YES":
        print("Cancelled. No changes.")
        return
    first = getpass.getpass("New password (12–64 printable ASCII characters): ")
    require(first == getpass.getpass("Repeat password: "), "Passwords do not match.")
    payload = archive(password_hash(first))
    del first
    stage(payload, disk)
    print(
        "Update verified. If ejection fails, eject FLOPAOS from Finder before removing it."
    )
    subprocess.run(["/usr/sbin/diskutil", "eject", "/dev/" + disk[0]], check=True)
    print("Boot flopaNX. Open Terminal > Admin > Check sudo and enter your password.")


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        EOFError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
        getpass.GetPassWarning,
        KeyboardInterrupt,
    ) as error:
        sys.exit("Owner setup stopped. " + str(error))
