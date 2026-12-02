# Catalyst Center 3.3.1 on a first-generation DN1

A first-generation Cisco DN1 (C220 M4) completed a lab reimage to Catalyst Center **3.3.1-75640** using its existing RAID and Legacy PXE. The installer fix assigns names to three healthy MegaRAID virtual drives whose controller-side names were empty. See [hardware observations and results](docs/validation.md).

Reimaging overwrites the appliance disks. Back up Catalyst Center and identify the boot virtual drive before continuing. The vendor does not support this release on DN1. Online upgrades and package behavior on DN1 remain unverified. Obtain the unmodified `CatC-SW-3.3.1-75640.iso` through Cisco and verify it against the download checksum. All builds take place locally.

## 1. Record the RAID layout and disk identities

### Check the RAID and boot virtual drive in CIMC

Connect to the Cisco IMC SSH CLI and inspect the storage adapter before booting a diagnostic environment. The lab DN2 (C220 M5) used `MRAID` with the following read-only commands. Use the slot shown by `show storageadapter` if yours differs.

```text
scope chassis
show storageadapter
scope storageadapter MRAID
show virtual-drive
show virtual-drive 0 detail
```

Record each virtual drive's number, name, health, capacity, RAID level, and `Boot Drive` flag. In the detail command, replace `0` with the drive number you want to inspect. In the lab comparison, the DN1 had three unnamed virtual drives and the DN2 had `SYSTEM`, `FUSION`, and `NDP`. VD0 was the boot drive on both. The equivalent web UI is **Storage → RAID controller → Virtual Drive Info**. [Cisco IMC storage CLI](https://www.cisco.com/c/en/us/td/docs/unified_computing/ucs/c/sw/cli/config/guide/4_3/b_cisco_ucs_c-series_cli_configuration_guide_43/b_Cisco_UCS_C-Series_CLI_Configuration_Guide_41_chapter_01010.html)

### Match the whole-disk WWNs in Linux

Boot a trusted Linux diagnostic environment with the appropriate MegaRAID driver and StorCLI available. CIMC supplies the RAID layout and boot designation. The patched installer opens Linux paths under `/dev/disk/by-id`, so verify those paths in the OS. The DN2 Redfish volume identifiers were UUIDs, and the DN1 Redfish response omitted volume identifiers. [Lab observations](docs/validation.md#why-disk-naming-failed)

```sh
sudo storcli /c0/vall show J
sudo storcli /c0/v0 show all J
lsblk -d -b -o NAME,SIZE,TYPE,WWN
ls -l /dev/disk/by-id/wwn-*
```

Use `storcli show` to check the controller number if it differs from `c0`. Run the detailed StorCLI query for each virtual drive and match its `SCSI NAA Id` to the whole-disk `wwn-0x…` link. Check its size against the RAID inventory. Copy [the example profile](dn1-profile.example.json) to a private file, set `wwns` to the three measured WWNs, and set `system_wwn` to the WWN of the boot VD recorded in CIMC. Keep the profile outside the repository.

The resolver activates when the three measured WWNs match exactly and all three controller names are empty. It checks the sizes in Linux sysfs before assigning the following roles.

| Role | Size in 512-byte sectors |
| --- | ---: |
| `disk-0` (boot) | 935544832 |
| `disk-1` | 3748046848 |
| `disk-2` | 7496093696 |

## 2. Rebuild the hybrid ISO

On Linux, install Bash, Python 3.10+, GNU coreutils, xorriso and squashfs-tools. Allow at least 55 GiB free alongside the output and run as root to preserve the SquashFS ownership and device nodes.

```sh
sudo bash rebuild-iso.sh \
  /path/to/CatC-SW-3.3.1-75640.iso \
  /path/to/CatC-SW-3.3.1-75640-dn1.iso \
  /path/to/dn1-profile.json
```

The builder checks the stock `udev-disk-name` SHA-256 for this build, adds the [original resolver](dn1_disk_names.py) to the MegaRAID code path, rebuilds `/casper/filesystem.squashfs`, and updates its entry in `/md5sum.txt`. It replays the original boot layout with xorriso and checks the BIOS and UEFI El Torito entries, GRUB MBR, GPT and Apple Partition Map. Including xorriso's padding in the image places the backup GPT at the last sector of the resulting file. A larger USB device has its own last sector. [xorriso boot layout and padding](https://manpages.debian.org/unstable/xorriso/xorriso.1.en.html)

The builder extracts the rebuilt SquashFS and manifest for readback, then prints the ISO SHA-512. Write the ISO to a new output path. Physical USB boot was unreliable in the lab. The [PXE guide](pxe/README.md) covers the route that completed installation.

## 3. Boot and verify

Follow the [PXE guide](pxe/README.md) to stage the ISO, select the DN1 Legacy PXE NIC for one boot, and start the reimage in the Maglev wizard. The configuration targets a single NIC MAC. After the installer reboots, confirm that the appliance boots from the internal RAID and that the authenticated **Software Management** page reports **3.3.1-75640**.

Run the resolver and patcher tests with `python3 -m unittest discover -s tests -v`.
