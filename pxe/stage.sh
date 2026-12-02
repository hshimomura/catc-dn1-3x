#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    echo "Usage: bash $0 REBUILT.iso NEW_STAGE_DIRECTORY" >&2
    exit 2
fi
iso=$(realpath -e -- "$1")
stage=$2
[[ -f "$iso" ]]
mkdir -- "$stage"
mkdir -p -- "$stage/http/catc" "$stage/tftp/pxelinux.cfg"
payload=$(realpath -e -- "$stage/http/catc")
syslinux_root=${SYSLINUX_ROOT:-/usr/lib}
bios_modules="$syslinux_root/syslinux/modules/bios"
cp -- "$syslinux_root/PXELINUX/lpxelinux.0" \
    "$bios_modules"/{ldlinux,menu,libcom32,libutil}.c32 "$stage/tftp/"
xorriso -abort_on FAILURE -indev "$iso" -osirrox on \
    -extract /casper/vmlinuz "$payload/vmlinuz" \
    -extract /casper/initrd.img "$payload/initrd.img"
staged_iso="$payload/CatC-SW-3.3.1-75640-dn1.iso"
if ! ln -- "$iso" "$staged_iso" 2>/dev/null; then
    cp --reflink=auto -- "$iso" "$staged_iso"
fi
sha512sum -- "$staged_iso"
