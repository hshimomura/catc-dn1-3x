"""Patch the narrowly scoped installer script and media checksum entry."""

import argparse
import ast
import hashlib
import json
import re
from pathlib import Path
from typing import cast

STOCK_SHA256 = "8d2c6c9d326cd6090d8cd1e3e389cee49e3c28b50eba5a7687f8311baa87dc3c"
WWN = re.compile(r"0x[0-9a-f]{32}")


def read_profile(path: Path) -> tuple[str, tuple[str, ...]]:
    data = cast(object, json.loads(path.read_text(encoding="utf-8")))
    if not isinstance(data, dict):
        raise TypeError("The DN1 profile must be a JSON object")
    fields = cast(dict[str, object], data)
    system = fields.get("system_wwn")
    wwns = fields.get("wwns")
    if not isinstance(system, str) or not isinstance(wwns, list):
        raise TypeError("Expected system_wwn and a list of WWNs")
    identifiers: list[str] = []
    for value in cast(list[object], wwns):
        if not isinstance(value, str) or not WWN.fullmatch(value.lower()):
            raise ValueError("Expected a 0x-prefixed, 32-digit WWN")
        identifiers.append(value.lower())
    system = system.lower()
    if len(identifiers) != 3 or len(set(identifiers)) != 3 or system not in identifiers:
        raise ValueError("Expected three distinct WWNs including system_wwn")
    return system, tuple(identifiers)


def patch_script(path: Path, system: str, wwns: tuple[str, ...]) -> None:
    original = path.read_bytes()
    if hashlib.sha256(original).hexdigest() != STOCK_SHA256:
        raise ValueError("Unexpected stock udev-disk-name SHA-256")
    source = original.decode("utf-8")
    resolver = Path(__file__).with_name("dn1_disk_names.py").read_text(encoding="utf-8")
    source = source.replace("_LOG_LEVEL =", f"{resolver}\n\n_LOG_LEVEL =", 1)

    tree = ast.parse(source)
    [megaraid] = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "extract_wwn_to_vd_mapping_megaraid"
    ]
    lines = source.splitlines(keepends=True)
    # Insert before the existing mapping log and return.
    log_line = megaraid.body[-2].lineno - 1
    lines.insert(
        log_line,
        f"    mapping = resolve_dn1_names(mapping, {system!r}, set({wwns!r}), read_dn1_sectors)\n",
    )
    patched = "".join(lines)
    _ = compile(patched, str(path), "exec")
    _ = path.write_text(patched, encoding="utf-8")


def patch_manifest(source: bytes, digest: str) -> bytes:
    pattern = rb"(?m)^[0-9a-fA-F]{32}(?= [ *](?:\./)?casper/filesystem\.squashfs\r?$)"
    updated, count = re.subn(pattern, digest.encode("ascii"), source)
    if count != 1:
        raise ValueError("Expected exactly one manifest entry for the SquashFS")
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.add_argument("script", type=Path)
    _ = parser.add_argument("profile", type=Path)
    _ = parser.add_argument("manifest", type=Path, nargs="?")
    _ = parser.add_argument("squashfs_md5", nargs="?")
    args = parser.parse_args()
    script = cast(Path, args.script)
    system, wwns = read_profile(cast(Path, args.profile))
    manifest = cast(Path | None, args.manifest)
    digest = cast(str | None, args.squashfs_md5)
    if manifest is None and digest is None:
        patch_script(script, system, wwns)
        return
    if manifest is None or digest is None or not re.fullmatch(r"[0-9a-f]{32}", digest):
        parser.error("Provide both the manifest path and the 32-digit SquashFS MD5")
    _ = manifest.write_bytes(patch_manifest(manifest.read_bytes(), digest))


if __name__ == "__main__":
    main()
