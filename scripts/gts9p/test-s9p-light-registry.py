#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""s9p-light-registry.py: VEML3328 entries out, timestamp cache extended.

Synthetic inputs only; the real ones hold per-unit calibration.
"""
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parent / "s9p-light-registry.py"


def tar(path, files):
    with tarfile.open(path, "w") as out:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            out.addfile(info, io.BytesIO(data))


def entry(name):
    return json.dumps({name: {"owner": "NA"}}).encode()


class LightRegistryTests(unittest.TestCase):
    def run_script(self, persist, vendor, cache):
        tmp = Path(self.tmp.name)
        tar(tmp / "persist.tar", persist)
        tar(tmp / "vendor.tar", vendor)
        (tmp / "cache").write_bytes(cache)
        out = tmp / "out"
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), str(tmp / "persist.tar"),
                                 str(tmp / "vendor.tar"), str(tmp / "cache"), str(out)],
                                capture_output=True, text=True)
        return result, out

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_light_entries_and_their_configs(self):
        base = {"sns_reg_config": {"owner": "NA", "/vendor/etc/sensors/config/stk31610_0.json":
                                   {"type": "int", "ver": "0", "data": "0"}}}
        result, out = self.run_script(
            {"sensors/registry/registry/veml3328_0": entry("veml3328_0"),
             "sensors/registry/registry/veml3328_0_platform.ambient_light.fac_cal": entry("cal"),
             "sensors/registry/registry/lsm6dso_0": entry("lsm6dso_0"),       # not ours
             "sensors/registry/registry/sns_reg_config": b"{}"},                 # not copied
            {"sensors/config/veml3328_0.json": b"{}",
             "sensors/config/kailua_veml3328_1.json": b"{}",
             "sensors/config/kailua_lsm6dso_0_0.json": b"{}"},
            json.dumps(base).encode())
        self.assertEqual(result.returncode, 0, result.stderr)
        files = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
        self.assertEqual(files, [
            "sensors/config/kailua_veml3328_1.json",
            "sensors/config/veml3328_0.json",
            "sensors/registry/sns_reg_config",
            "sensors/registry/veml3328_0",
            "sensors/registry/veml3328_0_platform.ambient_light.fac_cal",
        ])
        cache = json.loads((out / "sensors/registry/sns_reg_config").read_text())["sns_reg_config"]
        # The base stays; each new input is cached at timestamp 0, like the
        # epoch-normalised tree, so the DSP does not rebuild the registry.
        self.assertIn("/vendor/etc/sensors/config/stk31610_0.json", cache)
        for name in ("veml3328_0.json", "kailua_veml3328_1.json"):
            self.assertEqual(cache["/vendor/etc/sensors/config/" + name]["data"], "0")
        self.assertNotIn("/vendor/etc/sensors/config/kailua_lsm6dso_0_0.json", cache)

    def test_refuses_inputs_without_the_sensor(self):
        result, _out = self.run_script({"sensors/registry/registry/lsm6dso_0": entry("x")},
                                       {"sensors/config/veml3328_0.json": b"{}"},
                                       b'{"sns_reg_config": {}}')
        self.assertNotEqual(result.returncode, 0)

    def test_refuses_an_entry_that_is_not_json(self):
        result, _out = self.run_script({"sensors/registry/registry/veml3328_0": b"\x00garbage"},
                                       {"sensors/config/veml3328_0.json": b"{}"},
                                       b'{"sns_reg_config": {}}')
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
