# Hardware observations and results

## Why disk naming failed

The stock 3.3.1-75640 ISO still contains the `DN1-HW-APL` identifier in its zswap setup script. This led to checking individual installation stages for DN1 compatibility. The disk-naming failure was traced to the MegaRAID virtual-drive names.

On the lab DN1, `storcli` listed three healthy virtual drives but returned an empty `Name` for each. The stock `udev-disk-name` looked up each drive by its SCSI NAA identifier and used the controller name to form a link under `/dev/`. The empty name produced `/dev/` itself as the link path. The resulting `FileExistsError` prevented creation of `/run/udev-disk-name-done`, which the wizard was waiting for.

| CIMC virtual drive | Tested DN1 (DN1-HW-APL, C220 M4) | Comparison DN2 (DN2-HW-APL, C220 M5) |
| --- | --- | --- |
| Controller | UCSCMRAID12G | UCSC-RAID-M5 |
| VD0 | Empty, 456,809 MiB, boot | SYSTEM, 456,809 MiB, boot |
| VD1 | Empty, 1,830,101 MiB | FUSION, 1,830,101 MiB |
| VD2 | Empty, 3,660,202 MiB | NDP, 5,490,303 MiB |

With the observed DN2 names, the same name-to-path logic yields `/dev/system`, `/dev/fusion` and `/dev/ndp`. The DN2 CIMC Redfish view supplied UUID-form durable identifiers. Those identifiers are from a different observation surface than the DN1 Linux `/dev/disk/by-id/wwn-<WWN>` values. The latter were measured on the physical DN1 and are specific to its virtual drives. This comparison covers two lab appliances.

## Stock ISO boots after naming the virtual drives

On December 3, 2026, the same physical DN1 booted SystemRescue 13.03 over Legacy PXE on Intel i350 LOM2. SystemRescue verified the live filesystem checksum. With `nomdlvm` set, the internal VDs and their partitions had no mount points. StorCLI showed three optimal VDs with empty names, and `/c0 show bootdrive` reported `VD:0`.

StorCLI reported success setting `disk-0`, `disk-1`, and `disk-2` on VD0, VD1, and VD2 respectively. StorCLI read back the names and the boot role. `lsblk` recorded the same capacities and WWNs before and after. After both stock ISO tests, CIMC read back the names, original RAID levels, optimal status and VD0 as the boot drive. See the [reproduction steps](raid-naming.md).

| Stock ISO | Network media | SOL | vKVM |
| --- | --- | --- | --- |
| 3.3.1-75640 | Legacy PXE and Casper HTTP ISO download | ISO transfer completed. The systemd disk-naming service finished after the initial Maglev config and OEM device waits timed out. | Standard wizard at the Catalyst Center cluster Start/Join choice |
| 2.3.7.9 | Legacy PXE with read-only NFS and `toram` | NFS mounted read-only, media was copied to RAM and the serial login prompt appeared. | Standard wizard at the DNA Center cluster Start/Join choice |

The initial boot tests stopped at the Standard wizard. They established that the named VDs cleared the stock 3.3.1 disk-naming failure and that the stock 2.3.7.9 installer could start with the same names. The 3.3.1 reimage is recorded in the next section. A 2.3.7.x reimage with compatible backup restore and the firmware HII rename path remain unverified.

## Stock 3.3.1 Standard reimage on December 3, 2026

The follow-up run used the named VDs from the earlier test and the original `CatC-SW-3.3.1-75640.iso`. PXELINUX booted the kernel and initramfs extracted from that image over Legacy PXE on Intel i350 LOM2. The staged ISO resolved to the archived input. Its SHA-512 matched the archived source listed under [Initial builder verification](#initial-builder-verification).

| Time (JST) | Observation |
| --- | --- |
| 18:25 | Casper began retrieving the stock ISO over HTTP. |
| 18:30 | SOL recorded that the ISO transfer reached 100%. |
| 18:32 | SOL recorded disk-naming service completion. vKVM showed the Standard Maglev Configuration Wizard. |
| 18:57 | vKVM showed the installer copying system files during reimage. |
| 19:02 | SOL recorded the installer restarting the appliance. |
| 19:04 | SOL showed the installed kernel loading from internal RAID after the one-time PXE boot. |
| 19:07 | SOL and vKVM showed `Starting Post-Install operations`. |
| 19:39 | SOL showed the installer start deploying `uber-dnac 3.746.75640`. |
| 20:08 | The web endpoint returned HTTP 200 over HTTPS. |
| 20:24 | **System → Software Management** displayed **Release 3.3.1-75640** after sign-in. |
| 22:37 | A follow-up SOL check showed `uber-dnac 3.746.75640` in `DEPLOYED` state. |

The authenticated GUI displayed the installed release while deployment was still in progress. The follow-up SOL command `kubectl -n maglev-control-plane get mr uber-dnac` reported display version `3.3.1-75640` and a deployment duration of about 1 hour 47 minutes 32 seconds.

## WWNs measured on the physical DN1

These example WWNs were measured on the three RAID virtual drives of the physical DN1 used for this test. Method 1 compares drive identities before and after setting controller-side names. The Method 2 resolver obtains each drive's identity and the configured boot VD from StorCLI at boot.

| Linux path | Observation |
| --- | --- |
| `/dev/disk/by-id/wwn-0x6f80bcbeac3e3f40219ead904dc303a4` | Boot virtual drive (VD0) |
| `/dev/disk/by-id/wwn-0x6f80bcbeac3e3f40219eb2ea9f699b3c` | Other observed virtual drive |
| `/dev/disk/by-id/wwn-0x6f80bcbeac3e3f40219eb44cb485679c` | Other observed virtual drive |

## In-place upgrade scope

A separate test on DN1 found the 3.x in-place upgrade workflow stopped at the End-of-Service appliance check on the installed 2.3.7.11 environment. Cisco lists the first-generation medium appliance as unsupported on 2.3.7.11. The reimage result below does not establish an upgrade path. [Cisco Catalyst Center Upgrade Guide](https://www.cisco.com/c/en/us/td/docs/cloud-systems-management/network-automation-and-management/dna-center/upgrade/b_cisco_catalyst_center_upgrade_guide.pdf#page=38)

## Standard installation on the physical DN1 on December 2, 2026

This run used the earlier WWN-based patched ISO (Method 2). CIMC-mapped and vKVM-mapped virtual DVD attempts timed out. The working path used the DN1 Intel i350 LOM2 in Legacy PXE mode, an existing Kea server for addressing, dnsmasq ProxyDHCP and TFTP for the PXE loader, and Python HTTP for the kernel, initramfs and ISO.

| Time (JST) | Observation |
| --- | --- |
| 13:55 | SystemRescue reached its shell over the same network boot path. |
| 14:02–14:03 | DN1 fetched the Catalyst Center kernel, initramfs and ISO. |
| 14:22 | Installer finished copying the split application artifacts and rebooted. |
| 14:28 | Internal RAID boot reached `Starting Post-Install operations`. |
| 15:04 | Application deployment began for `uber-dnac 3.746.75640`. |
| 15:39 | HTTPS replied with HTTP 200. |
| 16:53 | The authenticated Software Management screen displayed `Release 3.3.1-75640`. |

This run recorded an installed build and a working GUI. Future online updates and the behavior of individual packages were outside the test.

## Hybrid ISO builder checks

The builder checks the stock `udev-disk-name` against the expected SHA-256 for 3.3.1-75640 before adding the [lexical resolver](../dn1_disk_names.py) to the MegaRAID code path. It rebuilds `/casper/filesystem.squashfs` and updates its entry in `/md5sum.txt`. After rebuilding the ISO, it reads back the SquashFS and manifest and prints the ISO SHA-512.

xorriso replays the original boot layout with `-boot_image any replay`. The builder checks the BIOS and UEFI El Torito entries, the GRUB MBR, GPT, and Apple Partition Map. With `-padding included`, the backup GPT header is at the last sector of the ISO file. A USB device larger than the ISO has its own last sector. [xorriso boot layout and padding](https://manpages.debian.org/unstable/xorriso/xorriso.1.en.html)

## Initial builder verification

The public builder was run on Linux with xorriso 1.5.6 and squashfs-tools 4.6.1 against an archived 3.3.1-75640 input. An earlier check of the lab source's internal MD5 manifest reported 14 mismatches outside the SquashFS. A successful Cisco signature check was not recorded for that copy. The builder replaces only the SquashFS checksum. Verify your own stock input against Cisco's published checksum.

The rebuilt media was checked for BIOS and UEFI El Torito entries, a GRUB MBR, GPT, and Apple Partition Map. The SquashFS, its manifest, and the patched naming script passed readback. The resolver and patcher passed seven unit tests. The primary and backup GPT headers and partition arrays passed CRC validation. The backup header is at LBA 60809683, the last sector of the rebuilt ISO. The Kea 2.6.3 reservation and dnsmasq 2.91 ProxyDHCP example passed syntax checks. The Kea-native metadata alternative was evaluated by configuration validation; the physical install used the ProxyDHCP path above.

In an isolated network namespace, TFTP returned the expected loader, BIOS module and MAC-specific configuration. Python HTTP returned byte-identical copies of the archived kernel and initramfs. The SHA-512 of the complete HTTP response matched the rebuilt image and the staged ISO.

| Lab artifact | SHA-512 |
| --- | --- |
| Archived 3.3.1-75640 source | `3c1e39c7266c029f8bbccf37f5ad12fec6b067a441ffcbf3c0e0253dd5f8b659a8f2d5c7259476777d286c88736b93a4788790acdb430ce291a6c657845c3b97` |
| Image rebuilt with the initial public builder | `8a15a8cd117c6ef878b33fb745cff5ceca35656d23aeb6f596f589eb311f163080cf654e30d8f934cd73abdde35027423f2a0f150daf6d25e6c46b77398616f7` |

These hashes identify the lab files. The table records the initial builder run and its archived input. The completed installation above predates the current lexical resolver. Filesystem metadata and tool versions can change the hash of a rebuild.

## Lexical profile boot validation on December 2, 2026

CIMC showed three unnamed, optimal virtual drives and marked VD0 as the boot drive. The hybrid ISO used in these hardware runs embedded the then-required lexical profile `{"boot_vd": 0}`. The builder checked the BIOS and UEFI El Torito entries and read back the patched SquashFS. Both GPT headers and arrays passed CRC validation, with the backup header at the last ISO sector. The build and PXE staging copies had the same SHA-512.

```text
4947e90dac3e1728936ea5e0970f2985ac359a7d457ef9322dd849b27c6eeff544353af72bdddb5ccacb2c71911d4fb66389a78854cb8b43bec866e927a2172c
```

The physical DN1 booted the 3.3.1-75640 derivative over Legacy PXE. With `dn1.lexical_report=1`, Serial over LAN recorded the following line after the installer created and read back all three aliases.

```text
DN1 lexical aliases verified: disk-0 -> sda, disk-1 -> sdb, disk-2 -> sdc
```

The live environment logged dependency failures for the Maglev config and OEM mount points before disk naming completed. With **Standard installer**, the vKVM showed the initial Maglev Configuration Wizard. That run ended at the wizard's initial screen.

The separate **Manufacture 3.3.1** run used the same ISO and confirmed that the PXE menu could start the stock 3.3.1 manufacturing workflow. Serial over LAN recorded the same three verified aliases. The silent installer cleared and recreated partitions on all three virtual drives, copied the Maglev system onto the installation partition, installed GRUB on `/dev/sda` and reported successful initialization of `/dev/disk/by-label/install1`. Serial over LAN and vKVM showed the installer proceed to Key Manager and TPM2 Manager initialization. Observation ended there. The application artifact copy and full installation completion were still unverified for this run.

## Manufacture on the physical DN1 without a per-appliance profile

The current builder takes two paths. Unit tests and a run of the patched stock extractor with simulated StorCLI responses verified that a matching boot VD enables the expected disk order. A conflicting, missing, or physical boot drive causes disk naming to stop before aliases are created. The rebuilt hybrid ISO passed BIOS and UEFI El Torito and SquashFS readback checks. An independent check verified both GPT CRCs and the backup header at the last ISO sector. The kernel, initramfs and optical GRUB configuration matched the image used in the earlier hardware run.

On December 2, 2026, the physical DN1 booted this ISO over Legacy PXE. The menu default was **Standard installer**, and **Manufacture 3.3.1** was selected for this run. CIMC reported VD0 as the configured boot drive. Serial over LAN confirmed `disk-0 -> sda, disk-1 -> sdb, disk-2 -> sdc` after installer-side boot VD discovery and alias readback.

The silent installer recreated the partitions on all three drives, installed GRUB on `/dev/sda`, completed `Copying install-artifacts`, and rebooted. The appliance loaded the installed kernel from the internal RAID, and vKVM displayed `Starting Post-Install operations`.

| Date and time (JST) | Observation |
| --- | --- |
| December 2, 21:52 | The first internal RAID boot reached `Starting Post-Install operations`. |
| December 2, 22:23 | The installer began waiting for `uber-dnac 3.746.75640` to deploy. |
| December 3, 00:13:57 | The release controller reported `DEPLOYED`. Its post-deployment actions took about 34 minutes. |
| December 3, 00:15 | The manufacturing cleanup began cordoning and draining the node. |
| December 3, 00:34–00:35 | CIMC still reported power on. SOL showed continuous uptime since the first RAID boot, and `mksserver` was `1/1 Running`. |
| December 3, 00:50 | After a manual restart from internal RAID, vKVM showed **STEP #0 / STATIC IP CONFIGURATION** in the Day 0 Maglev Configuration Wizard. |

This run was verified through the Day 0 prompt. The operator continued the configuration manually. The earlier Standard run reached the authenticated GUI with the initial WWN-based image. Its recorded HTTPS response and the Manufacture release status are different milestones, so the recorded times do not establish a comparable deployment duration.
