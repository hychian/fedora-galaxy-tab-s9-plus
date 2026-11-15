#!/bin/sh
# usbnet.sh — (root) runtime-only USB NCM gadget for a wired SSH path to the
# tablet (10.55.0.2/24; host side 10.55.0.1/24 on MAC 02:1a:11:00:00:01).
# Gone after reboot.
set -e
g=/sys/kernel/config/usb_gadget/gts9pnet
mkdir -p $g; cd $g
echo 0x1d6b > idVendor; echo 0x0104 > idProduct
mkdir -p strings/0x409; echo "Tab S9+ debug" > strings/0x409/product
mkdir -p configs/c.1 functions/ncm.usb0
echo 02:1a:11:00:00:01 > functions/ncm.usb0/host_addr
echo 02:1a:11:00:00:02 > functions/ncm.usb0/dev_addr
[ -e configs/c.1/ncm.usb0 ] || ln -s functions/ncm.usb0 configs/c.1/
[ -n "$(cat UDC)" ] || ls /sys/class/udc | head -1 > UDC
sleep 1
ifn=$(cat functions/ncm.usb0/ifname)
nmcli device set "$ifn" managed no 2>/dev/null || true
ip link set "$ifn" up
ip addr replace 10.55.0.2/24 dev "$ifn"
echo "ifname=$ifn"
