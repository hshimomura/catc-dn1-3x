# Catalyst Center 3.3.1 on a first-generation DN1

A first-generation Cisco DN1 (C220 M4) completed a lab reimage to Catalyst Center **3.3.1-75640** using its existing RAID and Legacy PXE. The installer fix assigns names to three healthy MegaRAID virtual drives whose controller-side names were empty. See [hardware observations and results](docs/validation.md).

Reimaging overwrites the appliance disks. Back up Catalyst Center and identify the boot virtual drive before continuing. The vendor does not support this release on DN1. Online upgrades and package behavior on DN1 remain unverified. Obtain the unmodified `CatC-SW-3.3.1-75640.iso` through Cisco and verify it against the download checksum. All builds take place locally.

## 1. Record the disk identities

In a trusted Linux diagnostic environment on the appliance, collect the controller inventory and compare it with the OS view. These commands read disk metadata.

```sh
sudo storcli /c0/vall show J
sudo storcli /c0/v0 show all J
lsblk -d -b -o NAME,SIZE,TYPE,WWN
ls -l /dev/disk/by-id/wwn-*
```

Run the second command for each virtual drive. Match each `SCSI NAA Id` with the corresponding whole-disk `wwn-0x…` symlink (exclude partition symlinks). Confirm the boot virtual drive in CIMC. Copy [the example profile](dn1-profile.example.json) to a private file and replace all three example WWNs with values measured on your appliance. Enter the boot drive under `system_wwn`. Keep the profile outside the repository. This release of the workaround recognizes the exact three-WWN set, with all three controller names empty, and checks the following sizes in Linux sysfs before assigning any names.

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
