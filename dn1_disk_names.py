"""Size-checked fallback for three unnamed lab DN1 MegaRAID drives."""

import os as _dn1_os
import stat as _dn1_stat
from collections.abc import Callable
from pathlib import Path


def read_dn1_sectors(wwn: str) -> int:
    path = _dn1_os.path.realpath(f"/dev/disk/by-id/wwn-{wwn}")
    if not _dn1_stat.S_ISBLK(_dn1_os.stat(path).st_mode):
        raise ValueError("DN1 WWN does not identify a block device")
    device = Path("/sys/class/block") / Path(path).name
    if (device / "partition").exists():
        raise ValueError("DN1 WWN identifies a partition")
    return int((device / "size").read_text(encoding="ascii"))


def resolve_dn1_names(
    mapping: dict[str, str],
    system_wwn: str,
    expected_wwns: set[str],
    read_sectors: Callable[[str], int],
) -> dict[str, str]:
    if mapping.keys() != expected_wwns or any(mapping.values()):
        return mapping

    names_by_sectors = {
        935544832: "disk-0",
        3748046848: "disk-1",
        7496093696: "disk-2",
    }
    resolved: dict[str, str] = {}
    for wwn in mapping:
        sectors = read_sectors(wwn)
        name = names_by_sectors.get(sectors)
        if name is None or (wwn == system_wwn) != (name == "disk-0"):
            raise ValueError(f"Unexpected DN1 virtual-drive size: {sectors} sectors")
        resolved[wwn] = name

    if len(set(resolved.values())) != len(expected_wwns):
        raise ValueError("Expected three distinct DN1 drive roles")
    return resolved
