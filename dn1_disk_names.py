"""Size-checked fallback for three unnamed lab DN1 MegaRAID drives."""

import os as _dn1_os
import re as _dn1_re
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


def read_dn1_device(wwn: str) -> tuple[str, int]:
    device = _dn1_block_device(wwn)
    if (device / "removable").read_text(encoding="ascii").strip() != "0":
        raise ValueError("DN1: expected a non-removable device")
    return device.name, int((device / "size").read_text(encoding="ascii"))


def parse_dn1_boot_vd(output: str) -> int:
    statuses = _dn1_re.findall(r"(?m)^[ \t]*Status[ \t]*=[ \t]*(\w+)[ \t]*\r?$", output)
    drives = [
        match[1]
        for match in _dn1_re.finditer(r"(?m)^[ \t]*BootDrive[ \t]+([^\r\n]+)", output)
    ]
    if statuses == ["Success"] and len(drives) == 1:
        virtual_drive = _dn1_re.fullmatch(r"VD:([0-9]+)", drives[0].strip())
        if virtual_drive is not None:
            return int(virtual_drive[1])
    raise ValueError("DN1: StorCLI did not report one configured boot virtual drive")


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
