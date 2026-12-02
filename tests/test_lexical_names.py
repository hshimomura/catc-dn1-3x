import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dn1_disk_names import (
    create_dn1_lexical_links,
    read_dn1_device,
    resolve_dn1_lexical_names,
)
from patch_iso import read_profile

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

    def test_lexical_profile_refuses_mixed_or_invalid_settings(self) -> None:
        example = Path(__file__).resolve().parents[1] / "dn1-lexical.example.json"
        self.assertEqual(read_profile(example), 0)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            for config in (
                '{"boot_vd":true}',
                '{"boot_vd":-1}',
                '{"boot_vd":0,"wwns":[]}',
            ):
                _ = path.write_text(config, encoding="utf-8")
                with self.subTest(config=config), self.assertRaises(ValueError):
                    _ = read_profile(path)

    def test_pre_recorded_wwn_profile_is_rejected(self) -> None:
        records = [f"0x{number:032x}" for number in range(1, 4)]
        configuration = {"system_wwn": records[0], "wwns": records}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            _ = path.write_text(json.dumps(configuration), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "boot_vd"):
                _ = read_profile(path)
