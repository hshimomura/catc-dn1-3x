# Legacy PXE for SystemRescue and Catalyst Center

Use a lab VLAN shared by the DN1 Intel i350 LOM and the PXE server. In these examples, the server is `192.0.2.10` on `eth1` and the boot NIC MAC is `02:00:00:00:00:01`. Substitute your network values. Use the physical LOM MAC for the selected boot-menu entry. The examples use TFTP (UDP 69 and transfer ports), HTTP (TCP 18080), and DHCP. ProxyDHCP also uses UDP 4011.

## Prepare the common server

On Debian, install `pxelinux`, `syslinux-common`, `xorriso`, and Python 3. The HTTP-capable loader is `/usr/lib/PXELINUX/lpxelinux.0`. Use the BIOS modules from the same Syslinux release.

```sh
stage="$HOME/dn1-pxe"
mkdir -p "$stage/http" "$stage/tftp/pxelinux.cfg"
cp /usr/lib/PXELINUX/lpxelinux.0 "$stage/tftp/"
cp /usr/lib/syslinux/modules/bios/{ldlinux,menu,libcom32,libutil}.c32 "$stage/tftp/"
python3 -u -m http.server 18080 --bind 192.0.2.10 --directory "$stage/http"
```

Run the HTTP process in its own terminal with access to the staged files. Set the client-specific config at `$stage/tftp/pxelinux.cfg/01-02-00-00-00-01`, using the lowercase MAC separated by dashes and prefixed with `01-`. Use one of the entries below at a time.

### Supply boot metadata

The hardware tests used **Kea for IP leases and dnsmasq for PXE metadata and TFTP**. Adapt [dnsmasq-proxy.conf](dnsmasq-proxy.conf) to the lab interface, subnet, boot NIC MAC, and absolute TFTP root. Check it with `dnsmasq --test --conf-file=/path/to/dnsmasq-proxy.conf`, then run `sudo dnsmasq --keep-in-foreground --conf-file=/path/to/dnsmasq-proxy.conf` in its own terminal. Confirm that DHCP gives the normal lease and ProxyDHCP assigns `lpxelinux.0` and the correct boot server to the DN1 MAC.

If Kea supplies the PXE metadata, add the [example reservation](kea-reservation.json) to the matching subnet's `reservations` array and serve the same TFTP files with a standalone TFTP server. The example uses BOOTP `siaddr` and `file` for the single client. Validate the whole candidate with `kea-dhcp4 -t /path/to/kea-dhcp4.conf`. Use a single source for PXE metadata. [Kea DHCPv4 reservations](https://kea.readthedocs.io/en/stable/arm/dhcp4-srv.html#reserving-next-server-server-hostname-and-boot-file-name)

### Select the DN1 boot device

In CIMC vKVM, use **F6** at POST and select the physical Legacy PXE NIC for one boot. The lab used `IBA GE Slot 0101` (LOM2). Check the TFTP logs for the loader and the per-MAC file. The entries below enable SOL on COM0 at 115200 baud and pass the NIC MAC to the live kernel as `BOOTIF`.

## Boot SystemRescue

Extract the whole `sysresccd` directory from the verified SystemRescue ISO into the HTTP root.

```sh
xorriso -abort_on FAILURE -indev /path/to/systemrescue-13.03-amd64.iso \
  -osirrox on -extract /sysresccd "$stage/http/sysresccd"
```

Set the MAC-specific config as follows. Preserve the trailing slash in `archiso_http_srv`.

```text
SERIAL 0 115200
DEFAULT rescue
LABEL rescue
    LINUX http://192.0.2.10:18080/sysresccd/boot/x86_64/vmlinuz
    APPEND initrd=http://192.0.2.10:18080/sysresccd/boot/x86_64/sysresccd.img archisobasedir=sysresccd ip=dhcp archiso_http_srv=http://192.0.2.10:18080/ checksum nomdlvm console=tty0 console=ttyS0,115200n8
    SYSAPPEND 3
```

Before booting, check that HTTP serves `sysresccd/x86_64/airootfs.sfs` and `sysresccd/x86_64/airootfs.sha512`. On the DN1, verify the root filesystem checksum passes and the SystemRescue prompt appears. Continue with the [StorCLI preflight](../docs/raid-naming.md#3-identify-the-controller-and-drives-in-storcli). [SystemRescue network boot](https://www.system-rescue.org/manual/PXE_network_booting/)

## Boot stock Catalyst Center media

### 3.3.1-75640 over HTTP

After assigning the VD names, stage the original ISO and extract its kernel and initramfs from that same image.

```sh
iso=/path/to/CatC-SW-3.3.1-75640.iso
payload="$stage/http/stock-331"
mkdir -p "$payload"
xorriso -abort_on FAILURE -indev "$iso" -osirrox on \
  -extract /casper/vmlinuz "$payload/vmlinuz" \
  -extract /casper/initrd.img "$payload/initrd.img"
ln "$iso" "$payload/CatC-SW-3.3.1-75640.iso" ||
  cp "$iso" "$payload/CatC-SW-3.3.1-75640.iso"
sha512sum "$iso" "$payload/CatC-SW-3.3.1-75640.iso"
```

Verify that both checksums match and use this MAC-specific Standard entry. The ISO is about 31 GB and Casper reads it into memory. The lab DN1 had 256 GiB RAM.

```text
SERIAL 0 115200
DEFAULT standard
LABEL standard
    LINUX http://192.0.2.10:18080/stock-331/vmlinuz
    APPEND initrd=http://192.0.2.10:18080/stock-331/initrd.img boot=casper ip=dhcp url=http://192.0.2.10:18080/stock-331/CatC-SW-3.3.1-75640.iso cloud-init=disabled union=overlay console=tty0 console=ttyS0,115200n8
    SYSAPPEND 2
```

Check SOL for the ISO transfer and the successful completion of the disk-naming service. Check vKVM for the initial Maglev Configuration Wizard with the Catalyst Center cluster Start/Join choices. To complete a reimage, configure the node in Standard, let the installer reboot to internal RAID, and check the installed release in **System → Software Management** after signing in. [Hardware observations](../docs/validation.md#stock-331-standard-reimage-on-december-3-2026)

### 2.3.7.9 over read-only NFS

The 2.3.7.9 initramfs uses NFS for network media. Serve its kernel and initramfs over HTTP, mount the original ISO read-only on the PXE server and export the mounted contents to the DN1 DHCP address only. For example, with an existing NFSv3-capable server and DN1 lease `192.0.2.20`:

```sh
iso=/path/to/CatC-SW-2.3.7.9.iso
payload="$stage/http/stock-2379"
mkdir -p "$payload"
xorriso -abort_on FAILURE -indev "$iso" -osirrox on \
  -extract /casper/vmlinuz "$payload/vmlinuz" \
  -extract /casper/initrd.img "$payload/initrd.img"

export_dir=/srv/dn1-2379
sudo mkdir -p "$export_dir"
sudo mount -t iso9660 -o loop,ro,nosuid,nodev,noexec "$iso" "$export_dir"
sudo exportfs -i -o ro,sync,root_squash,no_subtree_check "192.0.2.20:$export_dir"
```

```text
SERIAL 0 115200
DEFAULT standard
LABEL standard
    LINUX http://192.0.2.10:18080/stock-2379/vmlinuz
    APPEND initrd=http://192.0.2.10:18080/stock-2379/initrd.img boot=casper ip=dhcp netboot=nfs nfsroot=192.0.2.10:/srv/dn1-2379 toram cloud-init=disabled union=overlay console=tty0 console=ttyS0,115200n8
    SYSAPPEND 2
```

Check SOL for the read-only NFS mount and RAM copy of the media (about 42 GB). Check vKVM for the initial Maglev Configuration Wizard with the DNA Center cluster Start/Join choices. The lab stopped here without reimaging. After the RAM copy and wizard startup, remove the dedicated NFS export with `sudo exportfs -u "192.0.2.20:$export_dir"` and unmount it with `sudo umount "$export_dir"`. Stop the temporary PXE and HTTP processes when finished.

## Boot the patched 3.3.1 ISO (Method 2)

Use the existing helper for the rebuilt ISO. It creates a new stage, extracts the kernel and initramfs, and hard-links the ISO when possible. For a cross-filesystem copy, allow another 31 GB. When working from extracted Debian packages, point `SYSLINUX_ROOT` at their `usr/lib`.

```sh
stage="$HOME/catc-pxe"
bash pxe/stage.sh /path/to/CatC-SW-3.3.1-75640-dn1.iso "$stage"
install -m 0644 pxe/pxelinux.cfg "$stage/tftp/pxelinux.cfg/01-02-00-00-00-01"
```

Use the staged directories as the TFTP and HTTP roots. Update the MAC-specific file with your lab values and verify the staged ISO SHA-512 against the build output before booting.

1. Select **Standard installer (DN1 lexical disk mapping)** for the interactive wizard. Look for `DN1 lexical aliases verified` in SOL. After reimaging and the automatic reboot, confirm internal RAID boot and check the installed release in the authenticated GUI.
2. Select **Manufacture 3.3.1 (reimages disks)** only when you intend a silent reimage. The entry uses `manufacture=maglevsystemseed prime=true` and can repartition all three VDs without a second confirmation. Wait for `uber-dnac` to reach `DEPLOYED` and for the subsequent `Cordon` and `Drain` cleanup to finish. The tested DN1 stayed powered on. A normal manual reboot from internal RAID opened the Day 0 wizard at **STEP #0 / STATIC IP CONFIGURATION**.
3. Stop the temporary PXE and HTTP processes after the lab run.

See the [hardware results](../docs/validation.md) for the milestones reached with each menu option.
