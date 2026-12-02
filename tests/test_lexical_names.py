import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dn1_disk_names import (
    create_dn1_lexical_links,
    parse_dn1_boot_vd,
    read_dn1_device,
    resolve_dn1_lexical_names,
)

VOLUMES = [("ndp", 2), ("system", 0), ("data", 1)]
UNNAMED = {wwn: "" for wwn, _ in VOLUMES}
DEVICES = {
    "system": ("sda", 935544832),
    "data": ("sdb", 3748046848),
    "ndp": ("sdc", 7496093696),
}


class LexicalTests(unittest.TestCase):
    def test_controller_volumes_are_sorted_by_linux_name(self) -> None:
        self.assertEqual(
            resolve_dn1_lexical_names(UNNAMED, VOLUMES, 0, DEVICES.__getitem__),
            ("sda", "sdb", "sdc"),
        )

    def test_wrong_lexical_order_or_capacities_are_rejected(self) -> None:
        for devices in (
            {**DEVICES, "system": ("sdd", DEVICES["system"][1])},
            {**DEVICES, "data": ("sdb", DEVICES["ndp"][1])},
            {**DEVICES, "ndp": DEVICES["data"]},
        ):
            with self.subTest(devices=devices), self.assertRaises(ValueError):
                _ = resolve_dn1_lexical_names(UNNAMED, VOLUMES, 0, devices.__getitem__)

    def test_named_incomplete_and_duplicate_volumes_are_rejected(self) -> None:
        for names, volumes in (
            ({**UNNAMED, "data": "FUSION"}, VOLUMES),
            (UNNAMED, VOLUMES[1:]),
            (UNNAMED, [("ndp", 1), *VOLUMES[1:]]),
            (UNNAMED, [("ndp", 3), *VOLUMES]),
        ):
            with (
                self.subTest(names=names, volumes=volumes),
                self.assertRaises(ValueError),
            ):
                _ = resolve_dn1_lexical_names(names, volumes, 0, DEVICES.__getitem__)

    def test_removable_drive_is_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            device = Path(directory)
            _ = (device / "removable").write_text("1\n", encoding="ascii")
            with (
                patch("dn1_disk_names._dn1_block_device", return_value=device),
                self.assertRaisesRegex(ValueError, "non-removable"),
            ):
                _ = read_dn1_device("wwn")

    def test_link_readback_and_idempotent_retry(self) -> None:
        with TemporaryDirectory() as directory:
            dev = Path(directory)
            for name in ("sda", "sdb", "sdc"):
                (dev / name).touch()
            expected = "disk-0 -> sda, disk-1 -> sdb, disk-2 -> sdc"
            self.assertEqual(
                create_dn1_lexical_links(("sda", "sdb", "sdc"), dev), expected
            )
            self.assertEqual(
                create_dn1_lexical_links(("sda", "sdb", "sdc"), dev), expected
            )

    def test_conflict_is_detected_before_writing_any_links(self) -> None:
        with TemporaryDirectory() as directory:
            dev = Path(directory)
            for name in ("sda", "sdb", "sdc"):
                (dev / name).touch()
            (dev / "disk-2").symlink_to(dev / "sda")
            with self.assertRaises(FileExistsError):
                _ = create_dn1_lexical_links(("sda", "sdb", "sdc"), dev)
            self.assertFalse((dev / "disk-0").is_symlink())
            self.assertFalse((dev / "disk-1").is_symlink())

    def test_storcli_reports_a_virtual_boot_drive(self) -> None:
        output = """Controller = 0
Status = Success
Description = None

-----------------
Property Value
-----------------
BootDrive VD:0
-----------------
"""
        self.assertEqual(parse_dn1_boot_vd(output), 0)
        self.assertEqual(parse_dn1_boot_vd(output.replace("VD:0", "VD:17")), 17)

    def test_storcli_requires_one_unambiguous_virtual_boot_drive(self) -> None:
        for output in (
            "Status = Success\nBootDrive No Boot Drive",
            "Status = Success\nBootDrive PD:32_0",
            "Status = Success\nBootDrive VD:0\nBootDrive VD:1",
            "Status = Success\nBootDrive VD:0\nBootDrive PD:32_0",
            "Status = Failure\nBootDrive VD:0",
            "Status = Success",
        ):
            with (
                self.subTest(output=output),
                self.assertRaisesRegex(ValueError, "boot virtual drive"),
            ):
                _ = parse_dn1_boot_vd(output)

    def test_matching_sizes_do_not_override_controller_boot_drive(self) -> None:
        with self.assertRaisesRegex(ValueError, "boot VD or sizes"):
            _ = resolve_dn1_lexical_names(UNNAMED, VOLUMES, 1, DEVICES.__getitem__)
