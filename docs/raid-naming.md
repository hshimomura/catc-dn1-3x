# Name the DN1 RAID virtual drives

Use this runbook to give the existing MegaRAID virtual drives the names expected by the stock Catalyst Center 3.3.1 installer. The lab DN1 used a Cisco 12G SAS Modular RAID Controller (UCSCMRAID12G) and SystemRescue 13.03 x86-64.

## 1. Check the existing RAID in CIMC

Use **Storage → RAID controller → Virtual Drive Info**, or connect to the Cisco IMC SSH CLI and run the following read-only commands. Use the slot shown by `show storageadapter`. The lab DN1 reported `SLOT-HBA`.

```text
scope chassis
show storageadapter
scope storageadapter SLOT-HBA
show virtual-drive
show virtual-drive 0 detail
```

Record the name, RAID level, capacity, health and boot flag for each VD. Repeat the detail command for VD1 and VD2 if needed. Match all three drives to the layout below before applying the example names.

| VD | RAID level | Capacity reported by CIMC | Boot drive | Name to assign |
| --- | --- | ---: | --- | --- |
| VD0 | RAID 1 | 456,809 MB | Yes | `disk-0` |
| VD1 | RAID 1 | 1,830,101 MB | No | `disk-1` |
| VD2 | RAID 10 | 3,660,202 MB | No | `disk-2` |

All three VDs were `Optimal`. The CIMC 4.1 GUI guide documents naming during VD creation. Its **Edit Virtual Drive** dialog covers RAID migration and write policy. Keep the existing VDs in place for this procedure. [Cisco IMC 4.1 storage GUI](https://www.cisco.com/c/en/us/td/docs/unified_computing/ucs/c/sw/gui/config/guide/4_1/b_Cisco_UCS_C-series_GUI_Configuration_Guide_41/b_Cisco_UCS_C-series_GUI_Configuration_Guide_41_chapter_01100.html)

## 2. Boot SystemRescue

We chose [SystemRescue](https://www.system-rescue.org/) as the temporary Linux environment for the DN1 test. A 64-bit Debian Live image or Ubuntu Desktop's **Try Ubuntu** session can serve the same purpose if Linux detects the MegaRAID controller and you can run a compatible StorCLI binary as root. Keep the internal filesystems unmounted. The DN1 validation used SystemRescue 13.03, and the PXE entry and `nomdlvm` option below are specific to that distribution. [Debian Live images](https://www.debian.org/CD/live/) · [Try Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/tutorial/try-ubuntu-desktop/)

1. Download the x86-64 SystemRescue ISO and verify its published checksum. Prepare a Linux x86-64 StorCLI binary that supports your controller. Verify the download before extracting the binary. [SystemRescue downloads](https://www.system-rescue.org/Download/) · [Broadcom StorCLI setup and controller support](https://docs.broadcom.com/doc/pub-005681#page=182)
2. Open CIMC vKVM before restarting. At POST, use **F6** to select a one-time boot device. For the [Legacy PXE path used in this test](../pxe/README.md#boot-systemrescue), select `IBA GE Slot 0101` (Intel i350 LOM2).
3. For a local boot, map the SystemRescue ISO as a virtual DVD in CIMC or write it to a dedicated USB stick using the SystemRescue instructions, then select that device from **F6**. At the SystemRescue boot menu, edit the normal boot entry and append `nomdlvm` to disable automatic activation of md RAID, device mapper and LVM. These local-media paths were outside this DN1 naming test. [SystemRescue USB instructions](https://www.system-rescue.org/Installing-SystemRescue-on-a-USB-memory-stick/) · [SystemRescue boot options](https://www.system-rescue.org/manual/Booting_SystemRescue/)
4. At the `root@sysrescue` prompt, confirm that `cat /proc/cmdline` shows `nomdlvm`. Run `lsblk -o NAME,SIZE,TYPE,WWN,MOUNTPOINTS` and check that the three internal drives and their partitions have empty mount-point fields. Keep the internal filesystems unmounted.

## 3. Identify the controller and drives in StorCLI

Run the following from a root shell in the live environment. Replace the source with the path to the extracted, verified StorCLI binary on the diagnostic medium or in RAM. The lab fetched it from its HTTP server into `/run` and verified the transferred binary against its recorded SHA-512 before running it.

```sh
install -D -m 0700 /path/to/verified/storcli64 /run/dn1-raid/storcli
storcli=/run/dn1-raid/storcli
"$storcli" show
"$storcli" /c0/vall show
"$storcli" /c0 show bootdrive
lsblk -o NAME,SIZE,TYPE,WWN,MOUNTPOINTS
```

Check that `show` identifies the intended controller as `0`, that the three VDs match the table and are `Optl`, and that `show bootdrive` returns `VD:0`. StorCLI displayed their capacities as 446.102 GB, 1.745 TB and 3.490 TB. The name column was empty on the lab unit before this operation. Stop if the controller, topology or boot role differs from the example, or if a drive is unhealthy. The WWNs in `lsblk` are useful for comparing before and after. This method needs no per-appliance WWN list.

## 4. Set the VD names and read them back

Run one command at a time. Check for `Status = Success` and the expected VD and name before running the next command. This sets the controller's existing VD name. It preserves each VD's RAID level, capacity and boot role. [StorCLI set name reference](https://docs.broadcom.com/doc/12352476#page=35)

```sh
"$storcli" /c0/v0 set name=disk-0
"$storcli" /c0/v1 set name=disk-1
"$storcli" /c0/v2 set name=disk-2
```

Re-read the names and compare the boot role, status, sizes and WWNs with the baseline.

```sh
"$storcli" /c0/vall show
"$storcli" /c0 show bootdrive
lsblk -d -o NAME,SIZE,TYPE,WWN
```

CIMC also showed all three names after subsequent reboots. The observed boot drive was still VD0. The original 3.3.1 installer reads these names with its own StorCLI and uses them to create `/dev/disk-0`, `/dev/disk-1` and `/dev/disk-2` in its live environment.

## 5. Verify the stock installer

Follow the [stock ISO PXE instructions](../pxe/README.md#boot-stock-catalyst-center-media). Boot Standard and use vKVM to verify the initial Maglev Configuration Wizard. Stop at the Start/Join choice for a non-destructive smoke test. In the follow-up lab run, the stock 3.3.1 Standard installer reimaged the DN1, rebooted into internal RAID, and reached the authenticated Software Management page. The stock 2.3.7.9 installer reached its initial wizard on the same named RAID via read-only NFS and `toram`. [Hardware results](validation.md#stock-331-standard-reimage-on-december-3-2026)

## Unverified firmware alternative

Broadcom documents an editable **Name** field under **MegaRAID HII Configuration Utility → Virtual Drive Management → select an existing VD**. This is the controller's preboot utility. Its availability and the rename workflow on the lab DN1's Legacy configuration remain unverified. [Broadcom HII guide](https://docs.broadcom.com/doc/pub-005681#page=151)
