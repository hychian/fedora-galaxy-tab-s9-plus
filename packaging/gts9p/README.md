# S9+-only rootfs files

Files here are installed only into the SM-X810 image and its update ZIPs
(`scripts/gts9p/patch-release-rootfs.py`), never into the shared
`ubuntu-gts9u-device` package. Use this tree for configuration that cannot
check the board at runtime, such as `modprobe.d` options.
