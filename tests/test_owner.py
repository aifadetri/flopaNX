"""Verify the opt-in Mac owner kit without a card or an account change."""

import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from owner import setup


class OwnerTests(unittest.TestCase):
    def test_archive_has_only_the_first_boot_job(self):
        dummy = b"$6$test$" + b"A" * 86
        raw = setup.archive(dummy)
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            self.assertEqual(
                archive.getnames(),
                [setup.UNIT, setup.PROGRAM, setup.REQUEST, setup.LINK],
            )
            request = archive.getmember(setup.REQUEST)
            self.assertEqual((request.uid, request.gid, request.mode), (0, 0, 0o600))
            self.assertEqual(
                archive.extractfile(request).read(), b"flopa:" + dummy + b"\n"
            )
            link = archive.getmember(setup.LINK)
            self.assertTrue(link.issym())
            self.assertEqual(link.linkname, "../flopanx-owner.service")

    def test_reject_invalid_request(self):
        for invalid in [b"", b"not-a-hash", b"$6$test$" + b"A" * 86 + b"\nroot:bad"]:
            with self.assertRaises(ValueError):
                setup.archive(invalid)

    def test_safe_prompt(self):
        with (
            patch.object(setup.os, "access", return_value=True),
            patch.object(
                setup.subprocess, "check_output", return_value=b"output"
            ) as runner,
        ):
            for bad in [
                "short",
                "x" * 65,
                "abc" * 5 + "\n",
                "x" * 12 + " ",
                "пароль" * 4,
            ]:
                with self.assertRaises(ValueError):
                    setup.password_hash(bad)
            runner.assert_not_called()
            dummy = "sample input only"
            setup.password_hash(dummy)
            self.assertNotIn(dummy, str(runner.call_args.args))
            self.assertEqual(runner.call_args.kwargs["input"], dummy.encode() + b"\n")

    def test_stage_rejects_card_swap(self):
        with (
            tempfile.TemporaryDirectory() as name,
            patch.object(setup, "BOOT", Path(name).resolve()),
            patch.object(setup, "target", return_value=("other", "card")),
        ):
            with self.assertRaises(ValueError):
                setup.stage(b"example", ("disk", "id"))
            self.assertEqual(list(Path(name).iterdir()), [])

    def test_existing_update_is_preserved(self):
        with (
            tempfile.TemporaryDirectory() as name,
            patch.object(setup, "BOOT", Path(name).resolve()),
            patch.object(setup, "VOLUME") as vol,
            patch.object(setup, "info") as info,
        ):
            existing = Path(name) / "update.tar.gz"
            existing.write_bytes(b"pending")
            (Path(name) / "initramfs").write_bytes(b"fake")
            vol.is_mount.return_value = True
            info.side_effect = [
                {
                    "ParentWholeDisk": "diskX",
                    "MountPoint": str(vol),
                    "WritableVolume": True,
                    "DeviceIdentifier": "diskXs1",
                },
                {"Internal": False, "WholeDisk": True},
                {"Content": "Linux"},
            ]
            with (
                patch.object(setup, "INIT", setup.hashlib.sha256(b"fake").hexdigest()),
                self.assertRaisesRegex(ValueError, "pending"),
            ):
                setup.target()
            self.assertEqual(existing.read_bytes(), b"pending")
