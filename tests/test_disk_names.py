import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dn1_disk_names import read_dn1_device
from patch_iso import patch_lexical_script, patch_manifest


class DiskDeviceTests(unittest.TestCase):
    def test_non_block_path_fails(self) -> None:
        with (
            patch("dn1_disk_names._dn1_os.path.realpath", return_value="/dev/null"),
            self.assertRaisesRegex(ValueError, "block device"),
        ):
            _ = read_dn1_device("0x10000000000000000000000000000001")


class PatchTests(unittest.TestCase):
    def test_check_stock_hash_first(self) -> None:
        with TemporaryDirectory() as directory:
            target = Path(directory) / "udev-disk-name"
            _ = target.write_text("# different build\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                patch_lexical_script(target, 0)

    def test_manifest_updates_only_the_squashfs_entry(self) -> None:
        unrelated = b"0" * 32 + b" *./casper/vmlinuz\n"
        original = unrelated + b"1" * 32 + b"  ./casper/filesystem.squashfs\n"
        changed = patch_manifest(original, "2" * 32)
        self.assertEqual(changed, original.replace(b"1" * 32, b"2" * 32))
        with self.assertRaises(ValueError):
            _ = patch_manifest(unrelated, "2" * 32)
