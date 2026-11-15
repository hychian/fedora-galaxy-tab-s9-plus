#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""bdf-bisect.py — find the smallest set of DONOR BDF regions (or bytes) that,
spliced into BASE, makes the 5 GHz scan stronger than a threshold. This found
the S9+ 5 GHz front-end field (docs/gts9p/wifi.md).

  bdf-bisect.py --host tab --base ref.elf --donor bdwlang.elf \
      --fwsrc /home/USER/wlt/nfa765 [--bytes 0xcc67,0xcc6e,...] [--from-region 141]

Each test builds a one-entry board-2.bin (bdf.py), copies it to
$WLT/cand/ on the tablet and runs bdf-test.sh there (needs BSSID_PREFIX in the
tablet-side environment, see bdf-test.sh). The sudo password is asked once
and kept in memory only. Results are cached in bisect-state.json, so a run
can be resumed. Only use firmware that tolerates spliced BDFs (HSP.1.1-04866.5
does; 03125 crashes on any edit).
"""
import argparse, getpass, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdf

ap = argparse.ArgumentParser()
ap.add_argument("--host", required=True, help="ssh host (a ControlMaster connection is recommended)")
ap.add_argument("--base", required=True); ap.add_argument("--donor", required=True)
ap.add_argument("--fwsrc", required=True, help="firmware dir on the tablet for bdf-test.sh FWSRC")
ap.add_argument("--wlt", default=None, help="tablet work dir (default /home/<ssh user>/wlt)")
ap.add_argument("--bytes", help="comma list of payload offsets: bisect bytes instead of regions")
ap.add_argument("--from-region", type=int, default=0)
ap.add_argument("--threshold", type=float, default=-60.0)
ap.add_argument("--state", default="bisect-state.json"); ap.add_argument("--out", default="cand")
a = ap.parse_args()
base, donor = open(a.base, "rb").read(), open(a.donor, "rb").read()
REG = ([(int(x, 0), int(x, 0) + 1) for x in a.bytes.split(",")] if a.bytes
       else bdf.regions(base, donor))
pw = getpass.getpass("tablet sudo password: ") + "\n"
os.makedirs(a.out, exist_ok=True)
st = json.load(open(a.state)) if os.path.exists(a.state) else {"n": 0, "cache": {}}

W = None

def log(*x):
    print(time.strftime("%H:%M:%S"), *x, flush=True)

def ssh(cmd, t=40, stdin=None):
    return subprocess.run(["ssh", a.host, cmd], input=stdin, capture_output=True, text=True, timeout=t)

def wait_host():
    while True:
        try:
            if ssh("true", 15).returncode == 0: return
        except subprocess.TimeoutExpired: pass
        time.sleep(15)

def test(S):
    key = ",".join(map(str, sorted(S)))
    if key in st["cache"]: return st["cache"][key]
    st["n"] += 1; name = f"bb-{st['n']:03d}"
    p = bytearray(base)
    for k in S:
        s, e = REG[k]; p[bdf.OFF + s:bdf.OFF + e] = donor[bdf.OFF + s:bdf.OFF + e]
    path = f"{a.out}/{name}.bin"
    open(path, "wb").write(bdf.board2(bdf.BOARD_NAME, bdf.fix(bytes(p))))
    wait_host()
    subprocess.run(["scp", "-q", path, f"{a.host}:wlt/cand/"], check=True, timeout=60)
    try:
        ssh(f"sudo -S -p '' sh -c 'REBOOT_ON_CRASH=1 FWSRC={a.fwsrc} setsid nohup {W}/bdf-test.sh {name} </dev/null >/dev/null 2>&1 &'", 30, pw)
    except subprocess.TimeoutExpired: pass
    res, t0 = None, time.time()
    while res is None and time.time() - t0 < 900:
        time.sleep(8)
        try: r = ssh(f"awk '/^== /{{on=($2==\"{name}\")}} on' {W}/results.txt", 15)
        except subprocess.TimeoutExpired: continue
        if r.returncode != 0: wait_host(); continue
        if "rebooting" in r.stdout: res = "crash"
        elif "restored" in r.stdout or "restore:" in r.stdout:
            v = [float(l.split()[3]) for l in r.stdout.splitlines() if "scan 5" in l]
            res = max(v) if v else "noscan"
    st["cache"][key] = res; json.dump(st, open(a.state, "w"))
    log(f"{name} |S|={len(S)} -> {res}"); return res

def good(S):
    r = test(S); return isinstance(r, float) and r > a.threshold

def minimise(S, ctx=()):
    S = sorted(S)
    if len(S) == 1: return S
    x, y = S[:len(S) // 2], S[len(S) // 2:]
    if good(x + list(ctx)): return minimise(x, ctx)
    if good(y + list(ctx)): return minimise(y, ctx)
    mx = minimise(x, list(ctx) + y)
    return mx + minimise(y, list(ctx) + mx)

wait_host()
W = a.wlt or ssh("echo $HOME/wlt", 15).stdout.strip()
full = list(range(a.from_region, len(REG)))
log(f"{len(REG)} units, testing {len(full)}")
if not good(full): sys.exit("the full set is not good; nothing to minimise")
m = minimise(full)
log("MINIMAL", [(hex(REG[k][0]), REG[k][1] - REG[k][0]) for k in m])
