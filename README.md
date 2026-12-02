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

During installation, the bundled StorCLI reads the configured boot virtual drive with `/c0 show bootdrive` and obtains the SCSI NAA identifiers of the three unnamed MegaRAID virtual drives. The resolver matches those identifiers to non-removable Linux whole disks, sorts the Linux device names lexically, and uses the table below to check all three sizes. The first device must be the controller's configured boot VD. If the boot VD is missing, ambiguous, or inconsistent with the Linux order, disk naming stops before creating aliases. After verification, the resolver writes and reads back all three aliases. [Broadcom MegaRAID StorCLI guide](https://www.cisco.com/c/dam/en/us/td/docs/unified_computing/ucs/3rd-party/lsi/mrsas/userguide_june_2017/pub-005110_DB15-001199-08_2017-06-09_MR-614-SW-UG.pdf#page=232)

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
  /path/to/CatC-SW-3.3.1-75640-dn1.iso
```

The same image can be used for DN1 appliances with the matching RAID layout. [WWNs measured on the lab DN1](docs/validation.md#wwns-measured-on-the-physical-dn1)

The builder checks the stock `udev-disk-name` SHA-256 for this build, adds the [lexical resolver](dn1_disk_names.py) to the MegaRAID code path, rebuilds `/casper/filesystem.squashfs`, and updates its entry in `/md5sum.txt`. It replays the original boot layout with xorriso and checks the BIOS and UEFI El Torito entries, GRUB MBR, GPT and Apple Partition Map. Including xorriso's padding in the image places the backup GPT at the last sector of the resulting file. A larger USB device has its own last sector. [xorriso boot layout and padding](https://manpages.debian.org/unstable/xorriso/xorriso.1.en.html)

The builder extracts the rebuilt SquashFS and manifest for readback, then prints the ISO SHA-512. Physical USB boot was unreliable in the lab. The [PXE guide](pxe/README.md) covers the route that completed installation.

## 3. Boot and verify

Follow the [PXE guide](pxe/README.md) to stage the ISO and select the DN1 Legacy PXE NIC for one boot. **Standard installer** is the default choice. After the installer reboots, confirm that the appliance boots from the internal RAID and that the authenticated **Software Management** page reports **3.3.1-75640**.

**Manufacture** is an explicit choice that reimages the RAID virtual drives without a second confirmation. With the current ISO, the lab DN1 finished application deployment and reached the Day 0 configuration wizard after a manual restart from internal RAID. See the [Manufacture hardware result](docs/validation.md#manufacture-on-the-physical-dn1-without-a-per-appliance-profile).

Check the installer journal for the verified disk aliases. The PXE template includes `dn1.lexical_report=1` so the same line is visible over Serial over LAN.

Run the resolver and patcher tests with `python3 -m unittest discover -s tests -v`.
