# Legacy PXE and HTTP installation

Use a lab VLAN shared by the DN1 LOM (Intel i350) and the PXE server. The examples use `192.0.2.10`, interface `eth1`, and client MAC `02:00:00:00:00:01`. Substitute your lab values in the applicable configuration. The LOM MAC is the physical port selected in the boot menu. PXE requires TFTP (UDP 69 and transfer ports) and HTTP (TCP 18080). Allow DHCP on the lab VLAN and UDP 4011 when using ProxyDHCP.

## Stage the payload

On Debian, `pxelinux` provides `/usr/lib/PXELINUX/lpxelinux.0` (the variant with HTTP support) and `syslinux-common` provides `ldlinux.c32`, `menu.c32`, `libcom32.c32`, and `libutil.c32` under `/usr/lib/syslinux/modules/bios/`. Install both and use files from matching Syslinux versions. Stage as an unprivileged user in a directory readable by the HTTP and TFTP processes.

```sh
bash pxe/stage.sh /path/to/CatC-SW-3.3.1-75640-dn1.iso "$HOME/catc-pxe"
install -m 0644 pxe/pxelinux.cfg "$HOME/catc-pxe/tftp/pxelinux.cfg/01-02-00-00-00-00-01"
```

Edit the copied MAC-specific configuration with your HTTP address and rename it to match the actual MAC (lowercase hexadecimal separated by dashes, with prefix `01-`).

The staging script hard-links the ISO when both paths share a filesystem. Keep the staged image immutable while serving it. If the build ran as root, an unprivileged staging user may need ownership of the finished ISO to make a hard link. Otherwise allow another 31 GB for a copy. When using extracted Debian packages, set `SYSLINUX_ROOT` to their extracted `usr/lib` directory. Start HTTP on the lab-facing IP.

```sh
python3 -u -m http.server 18080 --bind 192.0.2.10 --directory "$HOME/catc-pxe/http"
```

Compare the staged ISO SHA-512 with the build output. Test HTTP and TFTP from the lab VLAN before booting. The ISO is about 31 GB and Casper downloads it into memory. The tested DN1 had 256 GiB RAM.

## Supply boot metadata

The hardware test used **Kea for IP leases and dnsmasq for PXE metadata and TFTP**. Leave Kea's existing lease configuration in place. Adapt [dnsmasq-proxy.conf](dnsmasq-proxy.conf), including the absolute `tftp-root` path. Check it with `dnsmasq --test --conf-file=/path/to/dnsmasq-proxy.conf`, then run `sudo dnsmasq --keep-in-foreground --conf-file=/path/to/dnsmasq-proxy.conf`. Confirm DHCP gives the normal lease and the PXE offer points the DN1 MAC at `lpxelinux.0` on the TFTP server.

Alternatively, on a lab where Kea supplies the PXE metadata, add the [example reservation](kea-reservation.json) to the matching subnet's `reservations` array and stage the same TFTP files using a standalone TFTP server. This uses BOOTP `siaddr` and `file` fields for the single client. Validate the whole candidate configuration with `kea-dhcp4 -t /path/to/kea-dhcp4.conf` before applying it. Use one source for PXE metadata. [Kea DHCPv4 reservations](https://kea.readthedocs.io/en/stable/arm/dhcp4-srv.html#reserving-next-server-server-hostname-and-boot-file-name)

## Boot once and check

1. In CIMC vKVM, open F6 at POST and choose the physical Legacy PXE NIC. The lab used `IBA GE Slot 0101` (LOM2).
2. Check for TFTP requests for the loader, the BIOS menu modules and the MAC-specific configuration. Check HTTP for the kernel and initramfs followed by the ISO. `SYSAPPEND 2` passes the MAC of the selected NIC to Linux as `BOOTIF`.
3. The PXE menu waits for an explicit selection. Choose **Standard installer (DN1 lexical disk mapping)** to use the Maglev wizard and review the inputs before confirming the reimage. Choose **Manufacture 3.3.1 (reimages disks)** only to start the silent manufacturing workflow. It uses the stock 3.3.1 Manufacture arguments `manufacture=maglevsystemseed prime=true` and can repartition all three RAID virtual drives without another prompt.
4. After the automatic reboot, check vKVM for internal RAID boot and post-install startup. With **Standard installer**, verify the installed release in the authenticated GUI. With **Manufacture**, wait for `uber-dnac` to reach `DEPLOYED` and for the subsequent `Cordon` and `Drain` cleanup to finish. The tested DN1 remained powered on after cleanup. A normal manual reboot from internal RAID opened the Day 0 Maglev Configuration Wizard at **STEP #0 / STATIC IP CONFIGURATION**.
5. Stop the temporary PXE and HTTP processes after the lab run.

The template includes console settings for CIMC Serial over LAN on COM0 at 115200 baud. After the ISO loads, look for the `DN1 lexical aliases verified` line. The [hardware results](../docs/validation.md) show the milestones reached with each menu option.
