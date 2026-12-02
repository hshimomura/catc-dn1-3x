import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from dn1_disk_names import read_dn1_sectors, resolve_dn1_names
from patch_iso import patch_manifest, patch_script, read_profile

EXAMPLE = Path(__file__).resolve().parents[1] / "dn1-profile.example.json"
SYSTEM = "0x10000000000000000000000000000001"
DATA = "0x10000000000000000000000000000002"
NDP = "0x10000000000000000000000000000003"
EMPTY = {NDP: "", SYSTEM: "", DATA: ""}
SECTORS = {SYSTEM: 935544832, DATA: 3748046848, NDP: 7496093696}


class ResolveTests(unittest.TestCase):
    def test_names_are_independent_of_enumeration(self) -> None:
        self.assertEqual(
            resolve_dn1_names(EMPTY, SYSTEM, set(EMPTY), SECTORS.__getitem__),
            {SYSTEM: "disk-0", DATA: "disk-1", NDP: "disk-2"},
        )

    def test_other_and_named_controllers_pass_through(self) -> None:
        read = Mock(side_effect=AssertionError("unexpected disk probe"))
        for mapping in ({**EMPTY, SYSTEM: "SYSTEM"}, {SYSTEM: "", DATA: ""}):
            self.assertIs(resolve_dn1_names(mapping, SYSTEM, set(EMPTY), read), mapping)
        read.assert_not_called()

    def test_unexpected_or_duplicate_roles_fail(self) -> None:
        for sectors in (
            {**SECTORS, DATA: 99},
            {**SECTORS, NDP: SECTORS[DATA]},
            {**SECTORS, SYSTEM: SECTORS[DATA], DATA: SECTORS[SYSTEM]},
        ):
            with self.assertRaises(ValueError):
                _ = resolve_dn1_names(EMPTY, SYSTEM, set(EMPTY), sectors.__getitem__)

    def test_non_block_path_fails(self) -> None:
        with (
            patch("dn1_disk_names._dn1_os.path.realpath", return_value="/dev/null"),
            self.assertRaisesRegex(ValueError, "block device"),
        ):
            _ = read_dn1_sectors(SYSTEM)


class PatchTests(unittest.TestCase):
    def test_check_stock_hash_first(self) -> None:
        with TemporaryDirectory() as directory:
            target = Path(directory) / "udev-disk-name"
            _ = target.write_text("# different build\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                patch_script(target, SYSTEM, tuple(sorted(EMPTY)))

    def test_example_profile_and_duplicate_check(self) -> None:
        self.assertEqual(read_profile(EXAMPLE), (SYSTEM, (SYSTEM, DATA, NDP)))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            _ = path.write_text(
                json.dumps({"system_wwn": SYSTEM, "wwns": [SYSTEM, DATA, DATA]}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                _ = read_profile(path)

    def test_manifest_updates_only_the_squashfs_entry(self) -> None:
        unrelated = b"0" * 32 + b" *./casper/vmlinuz\n"
        original = unrelated + b"1" * 32 + b"  ./casper/filesystem.squashfs\n"
        changed = patch_manifest(original, "2" * 32)
        self.assertEqual(changed, original.replace(b"1" * 32, b"2" * 32))
        with self.assertRaises(ValueError):
            _ = patch_manifest(unrelated, "2" * 32)
