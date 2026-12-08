# Building the kernel in GitHub Actions

`.github/workflows/kernel.yml` builds the kernel on every push to
`x810-improvements` that touches the kernel or the boot set, and on demand
(Actions → Kernel → Run workflow). The `kernel` job cross-builds on an
x86_64 runner inside a Fedora 45 container (clang 23), like the local
builds, so its configuration matches the published kernels; `package` runs
on an arm64 runner, so its Fedora aarch64 containers need no emulation.

| Job | Secrets | Output |
|---|---|---|
| `kernel` | none | `kernel-gts9uwifi` artifact: Image.gz, DTB, config, modules. No firmware |
| `package` | `FIRMWARE_TOKEN` | `gts9p-kernel` RPM with its boot set, uploaded to a release of the **private** firmware repository |

The boot set's `vendor_boot` carries the Bluetooth firmware, which may not
be published, so the RPM never becomes a workflow artifact of this public
repository. The firmware is deleted from the runner at the end of the job.

## Setting it up (owner, once)

1. **A private repository** for the firmware, e.g. `x810-firmware`
   (Settings: Private). Create a release tagged `firmware` with
   `vendor-firmware.tar` and its `SHA256SUMS`
   (`device-info/info/firmware/`, see [building.md](building.md)).
2. **A fine-grained token**: GitHub → Settings → Developer settings →
   Personal access tokens → Fine-grained tokens → Generate. Repository
   access: *Only select repositories* → the private firmware repository.
   Permissions: *Contents: Read and write*. Short expiry.
3. **In this repository**: Settings → Environments → New environment
   `private-firmware`. Add the secret `FIRMWARE_TOKEN` (the token) and the
   variable `FIRMWARE_REPO` (`owner/x810-firmware`). Optionally require a
   reviewer, so each package run waits for approval.
4. Optionally a variable `FIRMWARE_TAG` if the release tag is not
   `firmware`.

Without `FIRMWARE_REPO` the `package` job is skipped and only the kernel is
built. Pull requests from forks never receive the secret.

## What it does not do

It does not sign or publish anything to the dnf repository, and it does not
install anything on a tablet: download the RPM from the private release and
install it with `sudo dnf install ./gts9p-kernel-*.rpm`.
