"""Patch the narrowly scoped installer script and media checksum entry."""

import argparse
import hashlib
import re
from pathlib import Path
from typing import cast

STOCK_SHA256 = "8d2c6c9d326cd6090d8cd1e3e389cee49e3c28b50eba5a7687f8311baa87dc3c"


def source_with_resolver(path: Path) -> str:
    original = path.read_bytes()
    if hashlib.sha256(original).hexdigest() != STOCK_SHA256:
        raise ValueError("Unexpected stock udev-disk-name SHA-256")
    source = original.decode("utf-8")
    resolver = Path(__file__).with_name("dn1_disk_names.py").read_text(encoding="utf-8")
    return source.replace("_LOG_LEVEL =", f"{resolver}\n\n_LOG_LEVEL =", 1)


def write_patched_script(path: Path, source: str) -> None:
    _ = compile(source, str(path), "exec")
    _ = path.write_text(source, encoding="utf-8")


def patch_lexical_script(path: Path) -> None:
    source = source_with_resolver(path)
    source = source.replace(
        '    for virtual_drives in call_json["Controllers"]',
        '    volume_ids = []\n    for virtual_drives in call_json["Controllers"]',
        1,
    )
    assignment = '        mapping["0x{}".format(scsi_naa)] = name'
    source = source.replace(
        assignment,
        assignment
        + '\n        volume_ids.append(("0x{}".format(scsi_naa), int(vd_id)))',
        1,
    )
    source = source.replace(
        '    logging.info("VD Mapping: {}".format(mapping))\n    return mapping',
        '    boot = ShellCommand.run_command_with_poll(["/usr/bin/storcli", "/c0", "show", "bootdrive"])\n'
        + "    boot_vd = parse_dn1_boot_vd(boot.out)\n"
        + "    return resolve_dn1_lexical_names(mapping, volume_ids, boot_vd, read_dn1_device)",
        1,
    )
    # Keep ISO-specific controller discovery and retry behavior. Name all three
    # validated disks in one pass before the installer sees a completion marker.
    source, _ = source.rsplit('\nif __name__ == "__main__":', 1)
    entry_point = """
if __name__ == "__main__":
    try:
        if is_virtual_machine():
            raise ValueError("DN1 lexical naming requires a physical appliance")
        disks = extract_wwn_to_vd_mapping_megaraid()
        message = "DN1 lexical aliases verified: " + create_dn1_lexical_links(disks, Path("/dev"))
        logging.info("%s", message)
        if "dn1.lexical_report=1" in Path("/proc/cmdline").read_text().split():
            try:
                with open("/dev/console", "w", encoding="ascii") as console:
                    print(message, file=console, flush=True)
            except OSError:
                logging.warning("Could not write DN1 lexical readback to the boot console")
        _ = Path(_UDEV_DISK_NAME_DONE).write_text("done", encoding="ascii")
    except Exception:
        logging.exception("DN1 lexical disk naming failed")
        raise
"""
    write_patched_script(path, source + entry_point)


def patch_manifest(source: bytes, digest: str) -> bytes:
    pattern = rb"(?m)^[0-9a-fA-F]{32}(?= [ *](?:\./)?casper/filesystem\.squashfs\r?$)"
    updated, count = re.subn(pattern, digest.encode("ascii"), source)
    if count != 1:
        raise ValueError("Expected exactly one manifest entry for the SquashFS")
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    _ = commands.add_parser("script").add_argument("path", type=Path)
    manifest = commands.add_parser("manifest")
    _ = manifest.add_argument("path", type=Path)
    _ = manifest.add_argument("squashfs_md5")
    args = parser.parse_args()
    path = cast(Path, args.path)
    if cast(str, args.command) == "script":
        patch_lexical_script(path)
    else:
        digest = cast(str, args.squashfs_md5)
        if not re.fullmatch(r"[0-9a-f]{32}", digest):
            parser.error("Provide a 32-digit SquashFS MD5")
        _ = path.write_bytes(patch_manifest(path.read_bytes(), digest))


if __name__ == "__main__":
    main()
