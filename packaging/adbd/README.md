# gts9u-adbd

Ubuntu's `adbd` (source `android-platform-tools`, pinned in
`scripts/build-gts9u-adbd.sh`) rebuilt with its authorization restored, for
the Developer settings in Galaxy Companion.

Why a rebuild: Debian's `adbd-don-t-require-authorization-on-Linux.patch`
turns authorization off, and the archive package runs adbd as root from an
`adbd.service` it enables on installation, listening on USB and TCP 5555.
Any computer that could reach the tablet would get a root shell without a
prompt.

The rebuild:

- drops that Debian patch, so adbd requires RSA authorization again;
- applies `patches/gts9u-adbd-auth-socket-and-keys.patch`, which lets adbd
  create its framework socket from `ADBD_AUTH_SOCKET` and read approved keys
  from `ADBD_KEYS_FILE` (Linux only; nothing changes when they are unset);
- installs only the daemon, as `/usr/libexec/gts9u-adbd/adbd`, in a package
  named `gts9u-adbd`: no service, nothing enabled, nothing the archive's
  `adbd` package could overwrite.  An APT pin keeps that package out.

The daemon runs as the desktop user (`gts9u-adbd@<user>.service`); only the
USB gadget setup runs as root.  Galaxy Companion's agent answers the prompts.
Runtime libraries are the archive's own packages, unmodified.
