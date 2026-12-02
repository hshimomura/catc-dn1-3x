"""Size-checked fallback for three unnamed lab DN1 MegaRAID drives."""

import os as _dn1_os
import stat as _dn1_stat
from collections.abc import Callable
from pathlib import Path

DN1_SECTORS = (935544832, 3748046848, 7496093696)


def _dn1_block_device(wwn: str) -> Path:
    path = _dn1_os.path.realpath(f"/dev/disk/by-id/wwn-{wwn}")
    if not _dn1_stat.S_ISBLK(_dn1_os.stat(path).st_mode):
        raise ValueError("DN1 WWN does not identify a block device")
    device = Path("/sys/class/block") / Path(path).name
    if (device / "partition").exists():
        raise ValueError("DN1 WWN identifies a partition")
    return device


def read_dn1_sectors(wwn: str) -> int:
    return int((_dn1_block_device(wwn) / "size").read_text(encoding="ascii"))


def read_dn1_device(wwn: str) -> tuple[str, int]:
    device = _dn1_block_device(wwn)
    if (device / "removable").read_text(encoding="ascii").strip() != "0":
        raise ValueError("DN1: expected a non-removable device")
    return device.name, int((device / "size").read_text(encoding="ascii"))


def resolve_dn1_names(
    mapping: dict[str, str],
    system_wwn: str,
    expected_wwns: set[str],
    read_sectors: Callable[[str], int],
) -> dict[str, str]:
    if mapping.keys() != expected_wwns or any(mapping.values()):
        return mapping

    names_by_sectors = {size: f"disk-{index}" for index, size in enumerate(DN1_SECTORS)}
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


def resolve_dn1_lexical_names(
    mapping: dict[str, str],
    volumes: list[tuple[str, int]],
    boot_vd: int,
    read_device: Callable[[str], tuple[str, int]],
) -> tuple[str, ...]:
    if (
        len(mapping) != 3
        or any(mapping.values())
        or len(volumes) != 3
        or {wwn for wwn, _ in volumes} != mapping.keys()
        or len({vd for _, vd in volumes}) != 3
    ):
        raise ValueError(
            "DN1 lexical naming requires three distinct unnamed MegaRAID VDs"
        )

    ordered = sorted((read_device(wwn), vd) for wwn, vd in volumes)
    names = tuple(name for (name, _), _ in ordered)
    sizes = tuple(size for (_, size), _ in ordered)
    if len(set(names)) != 3 or ordered[0][1] != boot_vd or sizes != DN1_SECTORS:
        detail = f"{ordered!r}, boot VD {boot_vd}"
        raise ValueError(f"DN1 lexical order disagrees with boot VD or sizes: {detail}")
    return names


def create_dn1_lexical_links(disks: tuple[str, ...], dev: Path) -> str:
    dev = dev.resolve(strict=True)
    links = [(dev / f"disk-{index}", dev / name) for index, name in enumerate(disks)]
    for link, target in links:
        if link.is_symlink():
            if link.resolve(strict=True) == target:
                continue
            raise FileExistsError(f"{link} already points to another device")
        if link.exists():
            raise FileExistsError(f"{link} already exists")

    for link, target in links:
        if not link.is_symlink():
            link.symlink_to(target)

    for link, target in links:
        if not link.is_symlink() or link.resolve(strict=True) != target:
            raise ValueError(f"DN1 lexical readback failed for {link}")
    return ", ".join(f"{link.name} -> {target.name}" for link, target in links)
