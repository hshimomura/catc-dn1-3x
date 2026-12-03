# Catalyst Center 3.3.1 on a first-generation DN1

A first-generation Cisco DN1 (C220 M4) was reimaged with the stock **3.3.1-75640** ISO after its three MegaRAID virtual drives were named. Standard installation over Legacy PXE booted from internal RAID and the authenticated Software Management page displayed the installed release. See the [hardware observations](docs/validation.md#stock-331-standard-reimage-on-december-3-2026).

Reimaging overwrites the appliance disks. Back up Catalyst Center and identify the boot virtual drive before continuing. Obtain the ISO through Cisco and verify it against the published checksum. Catalyst Center 3.3.1 is outside Cisco's support scope on DN1. Online upgrades and individual packages on DN1 are outside the lab validation.

## Method 1 (recommended) — Name the RAID virtual drives and boot the stock ISO

1. Check the existing RAID layout, virtual-drive health and boot VD in CIMC.
2. Boot a temporary Linux environment. The lab used SystemRescue. Use StorCLI to identify the controller and to map the three VDs by size, RAID level and boot role. The lab DN1 used `VD0 → disk-0`, `VD1 → disk-1`, and `VD2 → disk-2`.
3. Read back the names, drive identities and boot VD. Boot the unmodified ISO in Standard mode and check the wizard before confirming a reimage.

Follow the [SystemRescue and StorCLI runbook](docs/raid-naming.md) and the [stock ISO PXE instructions](pxe/README.md#boot-stock-catalyst-center-media). The stock 3.3.1 disk-naming service finished successfully, and the follow-up Standard reimage reached the authenticated GUI. The stock 2.3.7.9 test reached its initial wizard with the same VD names. A full rollback requires reimaging to the 2.3.7.x version used for the backup and restoring compatible data. [Cisco's fallback procedure](https://www.cisco.com/c/en/us/td/docs/cloud-systems-management/network-automation-and-management/catalyst-center/articles/catalyst_center_3_2_x_upgrade.html)

Try the stock ISO first on future releases that use the same naming logic. Installer compatibility and release upgrades still need release-specific verification.

## Method 2 (fallback) — Patch and rebuild the 3.3.1 ISO

Use this path to reimage from the patched ISO while leaving the controller-side names blank. Confirm the existing RAID layout and boot VD with the [CIMC checks](docs/raid-naming.md#1-check-the-existing-raid-in-cimc).

During installation, the patched resolver reads the boot VD and the SCSI NAA identifiers of the three unnamed RAID VDs with the bundled StorCLI. It matches the identifiers to non-removable Linux whole disks, sorts their device names lexically, checks the three capacities and requires the first disk to be the boot VD. It then creates and reads back the aliases. [Lab WWN examples](docs/validation.md#wwns-measured-on-the-physical-dn1)

| Role | Size in 512-byte sectors |
| --- | ---: |
| `disk-0` (boot) | 935544832 |
| `disk-1` | 3748046848 |
| `disk-2` | 7496093696 |

### Rebuild the hybrid ISO

On Linux, install Bash, Python 3.10+, GNU coreutils, xorriso and squashfs-tools. Allow at least 55 GiB free alongside the output and run as root to preserve the SquashFS ownership and device nodes.

```sh
sudo bash rebuild-iso.sh \
  /path/to/CatC-SW-3.3.1-75640.iso \
  /path/to/CatC-SW-3.3.1-75640-dn1.iso
```

The builder patches `udev-disk-name`, rebuilds the installer filesystem, updates the ISO manifest, and verifies that the rebuilt image preserves the original hybrid boot layout. [Builder validation](docs/validation.md#hybrid-iso-builder-checks)

Physical USB boot of the Catalyst Center image was unreliable in the lab. The [patched ISO PXE guide](pxe/README.md#boot-the-patched-331-iso-method-2) covers the route that completed installation.

### Boot and verify

**Standard installer** is the default entry in the patched ISO PXE menu. After a confirmed reimage and installer reboot, check that the appliance boots from internal RAID and that the authenticated **Software Management** page reports **3.3.1-75640**.

**Manufacture** is an explicit choice that reimages the RAID virtual drives without a second confirmation. With the current ISO, the lab DN1 finished application deployment and reached the Day 0 configuration wizard after a manual restart from internal RAID. See the [Manufacture hardware result](docs/validation.md#manufacture-on-the-physical-dn1-without-a-per-appliance-profile).

Check the installer journal for the verified disk aliases. The PXE template includes `dn1.lexical_report=1` so the same line is visible over Serial over LAN.

Run the resolver and patcher tests with `python3 -m unittest discover -s tests -v`.
