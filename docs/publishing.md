# Publishing packages

The port's RPMs reach tablets through a signed dnf repository on GitHub,
[gts9p-fedora-packages](https://github.com/kat1ewolf/gts9p-fedora-packages),
browsable at <https://kat1ewolf.github.io/gts9p-fedora-packages/>.
`gts9p-device` installs `/etc/yum.repos.d/gts9p.repo` and the public key,
so `dnf upgrade` (and Galaxy Companion's update page) updates the port
together with Fedora.

## The usual round

1. Build: `scripts/build-rpms.sh libcamera` (or any packages).
2. Install the new RPMs on the tablet and test them.
3. Publish what is installed on the tablet:

   ```sh
   scripts/publish-packages.py --tablet novawolf@TABLET --push
   ```

   `GTS9P_TABLET` can hold the host instead.  GnuPG asks for the signing
   key's passphrase once.

`--build PKG ...` builds before publishing; `--latest` publishes the newest
build of everything instead of what the tablet has; RPM files on the command
line publish exactly those; `--dry-run` shows what would change; `--skip NAME ...` leaves those
packages as they are in the repository (for example `--skip gts9p-kernel`
while the tablet runs a test kernel).  Without
`--push` the result is committed to the packages repository but not pushed.

## Droidloom (Android apps)

The Android subsystem's packages are not built by `build-rpms.sh`.  On a
new Droidloom release (its `packages` release on GitHub):

```
# on the tablet (aarch64), from a copy of packaging/droidloom:
./build-host-programs.sh v<version>-<release> ~/droidloom-port/out
# here:
scp -r tablet:droidloom-port/out work/droidloom-host-programs
scripts/build-droidloom-rpms.sh work/droidloom-host-programs
scripts/publish-packages.py --push work/build/out/droidloom-rpms/aarch64/*.rpm
```

`droidloom-base` and `droidloom-gapps` change rarely; the publisher skips
versions the repository already holds.  Explicit RPM paths publish exactly
those packages, so publish the port's own packages in a separate run.

## What it does

- Copies each chosen RPM into `work/publish/fedora-45-aarch64/` (the build
  output is never modified) and signs it with the repository key.
- Uploads new RPMs to the release `fedora-45-aarch64` of the packages
  repository.  The newest three builds of every package stay, so
  `dnf downgrade` can go back.  Older ones leave the release only after the
  new repodata is pushed and Pages has had time to update.
- Writes the repodata (`createrepo_c --baseurl` pointing at the release),
  signs `repomd.xml`, and regenerates the package browser
  (`packaging/publish/`: `index.html`, `app.js`, `style.css`, README) and
  `fedora/45/aarch64/packages.json`.
- Commits to the packages repository and, with `--push`, pushes it.

Debuginfo, debugsource and source RPMs are never published.  Packages not
installed on the tablet (the `-devel` ones, `libssc-tests`) are skipped in
`--tablet` mode.

## The signing key

`GTS9P Fedora Packages <kat1ewolf@users.noreply.github.com>`, RSA 4096, key
ID `DAC2AEFA5D1814BE`, fingerprint
`02F3 B1B6 97A8 8512 BB15  EAEC DAC2 AEFA 5D18 14BE`, expires 2031-12-06.

- The private key lives only in the owner's `~/.gnupg` on the build PC, with
  an offline backup.  It never goes into any repository.
- The public key is `packaging/gts9p/usr/share/gts9p/RPM-GPG-KEY-gts9p`
  (installed by `gts9p-device`) and `RPM-GPG-KEY-gts9p` on the site.
- dnf checks the packages (`gpgcheck=1`) and the repository metadata
  (`repo_gpgcheck=1`).  The repository has `priority=10`, so the port's
  builds of packages Fedora also ships always win over Fedora's.
- Before the key expires: `gpg --quick-set-expire DAC2AEFA5D1814BE 5y`,
  then publish a `gts9p-device` with the re-exported public key.

## Needs

`rpm`, `rpmsign`, `createrepo_c`, `gpg`, `git`, `ssh` and the GitHub CLI
(`gh auth login` once), and a clone of the packages repository next to this
one (`../gts9p-fedora-packages`, or `GTS9P_PACKAGES_REPO`).
