#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The S9+ light sensor's entries for the X910 sensor tree the image ships.

The S9+ runs the X910's HexagonFS sensor tree
(/usr/share/qcom/sm8550/Samsung/gts9uwifi/sensors).  Motion sensors are the
same parts on both tablets; the light sensor is not: the X910 has a
Sensortek STK31610, the S9+ a Capella VEML3328.  With only the X910's
entries the DSP never starts a physical light driver ("ambient_light" has
no SUID), and Samsung's auto_brightness sensor, which is fed by it, never
reports a sample.

This adds what One UI generated on the S9+ itself, from the owner's
`persist` partition (read-only copy: collect-device-info / the
porting log), and the S9+'s own config JSONs from vendor/etc/sensors:

  sensors/registry/veml3328_*              the registry entries, factory
                                           calibration included
  sensors/config/{kailua_,}veml3328_*.json the inputs they came from
  sensors/registry/sns_reg_config          the base cache plus those inputs

The registry must be complete before the DSP reads it: a config file whose
timestamp is not in sns_reg_config makes the DSP rebuild the whole registry,
which hexagonrpcd cannot complete, and no sensor is published
(ubuntu-gts9u-sensor-registry).  The tree is normalised to the epoch, so
the new inputs are recorded with timestamp 0 like the rest.

The X910 entries stay: an update cannot delete files, and their driver
simply finds no chip.

    s9p-light-registry.py PERSIST_SENSORS_TAR VENDOR_ETC_SENSORS_TAR \
        BASE_SNS_REG_CONFIG OUTPUT_DIR

writes OUTPUT_DIR/sensors/... laid out like the tree.  The output holds
per-unit calibration: it is for this tablet only and stays out of git.
"""
import json
from pathlib import PurePosixPath
import sys
import tarfile

PREFIX = "veml3328"
CONFIG_PATH = "/vendor/etc/sensors/config/"


def registry_entries(persist_tar):
    with tarfile.open(persist_tar) as tar:
        found = {}
        for member in tar.getmembers():
            path = PurePosixPath(member.name)
            if (member.isfile() and str(path.parent) == "sensors/registry/registry"
                    and path.name.startswith(PREFIX)):
                found[path.name] = tar.extractfile(member).read()
    if not found:
        sys.exit(f"no {PREFIX} registry entries in {persist_tar}")
    for name, data in found.items():
        json.loads(data)  # every entry is a JSON object; refuse anything else
    return found


def config_files(vendor_tar):
    with tarfile.open(vendor_tar) as tar:
        found = {}
        for member in tar.getmembers():
            path = PurePosixPath(member.name)
            if (member.isfile() and str(path.parent) == "sensors/config"
                    and PREFIX in path.name and path.name.endswith(".json")):
                found[path.name] = tar.extractfile(member).read()
    if not found:
        sys.exit(f"no {PREFIX} config in {vendor_tar}")
    return found


def merged_cache(base, configs):
    """The base sns_reg_config with timestamp 0 for every new input."""
    cache = json.loads(base)
    entries = cache["sns_reg_config"]
    for name in sorted(configs):
        entries.setdefault(CONFIG_PATH + name, {"type": "int", "ver": "0", "data": "0"})
    return json.dumps(cache, separators=(",", ":")).encode()


def main(argv):
    if len(argv) != 5:
        sys.exit(__doc__)
    persist_tar, vendor_tar, base_cache, out = argv[1:]
    registry = registry_entries(persist_tar)
    configs = config_files(vendor_tar)
    cache = merged_cache(open(base_cache, "rb").read(), configs)
    root = PurePosixPath(out)
    from pathlib import Path
    for name, data in registry.items():
        Path(root / "sensors/registry" / name).parent.mkdir(parents=True, exist_ok=True)
        Path(root / "sensors/registry" / name).write_bytes(data)
    for name, data in configs.items():
        Path(root / "sensors/config" / name).parent.mkdir(parents=True, exist_ok=True)
        Path(root / "sensors/config" / name).write_bytes(data)
    Path(root / "sensors/registry/sns_reg_config").write_bytes(cache)
    print(f"{len(registry)} registry entries, {len(configs)} configs: "
          + ", ".join(sorted(configs)))


if __name__ == "__main__":
    main(sys.argv)
