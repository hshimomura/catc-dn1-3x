#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

if (( EUID != 0 || $# != 3 )); then
    echo "Usage: sudo bash $0 INPUT.iso NEW_OUTPUT.iso DN1_PROFILE.json" >&2
    exit 2
fi

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
input=$(realpath -e -- "$1")
output=$(realpath -m -- "$2")
profile=$(realpath -e -- "$3")
if [[ ! -f "$input" || ! -f "$profile" || -e "$output" || -L "$2" ]]; then
    echo "Provide an ISO and profile file, and choose a fresh output path." >&2
    exit 2
fi

work=$(mktemp -d -- "$(dirname -- "$output")/.catc-iso.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
squash=/casper/filesystem.squashfs
script=usr/local/bin/udev-disk-name

xorriso -abort_on FAILURE -indev "$input" -osirrox on \
    -extract "$squash" "$work/source.squashfs" \
    -extract /md5sum.txt "$work/md5sum.txt"
unsquashfs -strict-errors -processors 4 -d "$work/rootfs" "$work/source.squashfs"
python3 "$project/patch_iso.py" "$work/rootfs/$script" "$profile"
mksquashfs "$work/rootfs" "$work/new.squashfs" \
    -noappend -comp gzip -b 131072 -processors 4 -exit-on-error

digest=$(md5sum -- "$work/new.squashfs")
chmod u+w "$work/md5sum.txt"
python3 "$project/patch_iso.py" "$work/rootfs/$script" "$profile" \
    "$work/md5sum.txt" "${digest%% *}"

xorriso -abort_on FAILURE -indev "$input" -outdev "$work/result.iso" \
    -compliance no_emul_toc -padding included -overwrite on -map "$work/new.squashfs" "$squash" \
    -map "$work/md5sum.txt" /md5sum.txt \
    -boot_image any replay -commit -end

xorriso -abort_on FAILURE -indev "$work/result.iso" -report_el_torito plain \
    -report_system_area plain -osirrox on \
    -extract "$squash" "$work/readback.squashfs" \
    -extract /md5sum.txt "$work/readback.md5" >"$work/boot.txt"
grep -Eq '^El Torito boot img : +1 +BIOS +y +none' "$work/boot.txt"
grep -Eq '^El Torito boot img : +2 +UEFI +y +none' "$work/boot.txt"
grep -Eq '^System area summary:.*grub2-mbr.*GPT.*APM' "$work/boot.txt"
grep -Eq '^GPT partition path : +[0-9]+ +/efi[.]img$' "$work/boot.txt"
grep -Eq '^APM partition type :.*Apple_HFS' "$work/boot.txt"
size=$(stat -c %s -- "$work/result.iso")
last_lba=$(awk '/^GPT lba range / { print $NF }' "$work/boot.txt")
[[ "$last_lba" == "$((size / 512 - 1))" ]]
cmp -- "$work/md5sum.txt" "$work/readback.md5"
cmp -- "$work/new.squashfs" "$work/readback.squashfs"
unsquashfs -cat "$work/readback.squashfs" "$script" | cmp -- "$work/rootfs/$script" -

ln -T -- "$work/result.iso" "$output"
sha512sum -- "$output"
