# Catalyst Center 3.3.1 on a first-generation DN1

A first-generation Cisco DN1 (C220 M4) completed a lab reimage to Catalyst Center **3.3.1-75640** using its existing RAID and Legacy PXE. The installer fix assigns names to three healthy MegaRAID virtual drives whose controller-side names were empty. See [hardware observations and results](docs/validation.md).

Reimaging overwrites the appliance disks. Back up Catalyst Center and identify the boot virtual drive before continuing. The vendor does not support this release on DN1. Online upgrades and package behavior on DN1 remain unverified. Obtain the unmodified `CatC-SW-3.3.1-75640.iso` through Cisco and verify it against the download checksum. All builds take place locally.

## 1. Confirm the RAID layout and boot virtual drive

### Check the RAID and boot virtual drive in CIMC

Connect to the Cisco IMC SSH CLI and inspect the storage adapter before booting a diagnostic environment. The lab DN1 (C220 M4) used `SLOT-HBA` with the following read-only commands. The lab DN2 used `MRAID`. Use the slot shown by `show storageadapter`.

```text
scope chassis
show storageadapter
scope storageadapter SLOT-HBA
show virtual-drive
show virtual-drive 0 detail
```

Record each virtual drive's number, name, health, capacity, RAID level, and `Boot Drive` flag. In the detail command, replace `0` with the drive number you want to inspect. In the lab comparison, the DN1 had three unnamed virtual drives and the DN2 had `SYSTEM`, `FUSION`, and `NDP`. VD0 was the boot drive on both. The equivalent web UI is **Storage → RAID controller → Virtual Drive Info**. [Cisco IMC storage CLI](https://www.cisco.com/c/en/us/td/docs/unified_computing/ucs/c/sw/cli/config/guide/4_3/b_cisco_ucs_c-series_cli_configuration_guide_43/b_Cisco_UCS_C-Series_CLI_Configuration_Guide_41_chapter_01010.html)

### Set the boot virtual drive

Copy the [example profile](dn1-lexical.example.json) to `dn1-profile.json`. Set `boot_vd` to the VD number marked as the boot drive in CIMC. VD0 was the boot drive on the tested DN1.

```sh
cp dn1-lexical.example.json dn1-profile.json
```

During installation, StorCLI supplies the SCSI NAA identifiers of the three unnamed MegaRAID virtual drives. The resolver matches those identifiers to their non-removable Linux whole disks and sorts the Linux device names lexically. It requires the first device to be the boot VD recorded in CIMC and verifies all three sector counts against the table below. It reads back all three aliases before signalling completion. The build profile needs only `boot_vd`. [WWNs measured on the lab DN1](docs/validation.md#wwns-measured-on-the-physical-dn1)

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
  dn1-profile.json
```

The builder checks the stock `udev-disk-name` SHA-256 for this build, adds the [lexical resolver](dn1_disk_names.py) to the MegaRAID code path, rebuilds `/casper/filesystem.squashfs`, and updates its entry in `/md5sum.txt`. It replays the original boot layout with xorriso and checks the BIOS and UEFI El Torito entries, GRUB MBR, GPT and Apple Partition Map. Including xorriso's padding in the image places the backup GPT at the last sector of the resulting file. A larger USB device has its own last sector. [xorriso boot layout and padding](https://manpages.debian.org/unstable/xorriso/xorriso.1.en.html)

The builder extracts the rebuilt SquashFS and manifest for readback, then prints the ISO SHA-512. Write the ISO to a new output path. Physical USB boot was unreliable in the lab. The [PXE guide](pxe/README.md) covers the route that completed installation.

## 3. Boot and verify

Follow the [PXE guide](pxe/README.md) to stage the ISO, select the DN1 Legacy PXE NIC for one boot, and select the standard installer. The menu also offers an explicit Manufacture selection that starts a silent reimage. The PXE configuration targets a single NIC MAC. After the installer reboots, confirm that the appliance boots from the internal RAID and that the authenticated **Software Management** page reports **3.3.1-75640**.

Check the installer journal for the verified disk aliases. The PXE template includes `dn1.lexical_report=1` so the same line is visible over Serial over LAN.

Run the resolver and patcher tests with `python3 -m unittest discover -s tests -v`.
