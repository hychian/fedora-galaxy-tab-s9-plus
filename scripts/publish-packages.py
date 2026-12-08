#!/usr/bin/python3 -I
# SPDX-License-Identifier: MIT
"""Publish the port's RPMs as a signed dnf repository on GitHub.

    scripts/publish-packages.py [--build PKG ...] [--tablet HOST | --latest | RPM ...]
                                [--push] [--dry-run]

The RPMs go into a GitHub release of the packages repository (one rolling
release per Fedora version and architecture, e.g. fedora-45-aarch64); the
repodata, the signing key, the .repo file and a package browser go into the
repository itself, which GitHub Pages serves.  The repodata points every
package at its release download, so no RPM is ever committed to git.

Which builds are published (from work/build/out/gts9p-rpms):
  --tablet HOST   the versions installed on that tablet (default:
                  $GTS9P_TABLET): what was tested is what ships
  --latest        the newest build of every package
  RPM ...         exactly these files
--build PKG runs scripts/build-rpms.sh for those packages first.
--skip NAME ... leaves those packages as they are in the repository (for
example gts9p-kernel while the tablet runs a test kernel).

Each chosen RPM is copied and signed (the build output is never modified),
uploaded, and the newest KEEP versions of every package stay in the
repository so a bad update can be rolled back with dnf downgrade.

Needs: rpm, rpmsign, createrepo_c, gpg (the signing key), gh (logged in),
git, and ssh for --tablet.
"""

import argparse
import datetime
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PORT = Path(os.environ.get("PORT_DIR", REPO.parent))
OUT = PORT / "work/build/out/gts9p-rpms"
SITE = Path(os.environ.get("GTS9P_PACKAGES_REPO", PORT / "gts9p-fedora-packages"))
CACHE_ROOT = PORT / "work/publish"
WEB = REPO / "packaging/publish"

GITHUB = "kat1ewolf/gts9p-fedora-packages"
PAGES = "https://kat1ewolf.github.io/gts9p-fedora-packages"
KEY_ID = "DAC2AEFA5D1814BE"
RELEASE = os.environ.get("FEDORA_RELEASE", "45")
ARCH = "aarch64"
KEEP = 3

TAG = f"fedora-{RELEASE}-{ARCH}"
REPO_PATH = f"fedora/{RELEASE}/{ARCH}"
DOWNLOAD = f"https://github.com/{GITHUB}/releases/download/{TAG}/"
SKIP = re.compile(r"-(debuginfo|debugsource)-|\.src\.rpm$")


def log(msg):
    print(f"publish: {msg}", flush=True)


def die(msg):
    print(f"publish: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd, **kw):
    kw.setdefault("check", True)
    return subprocess.run(cmd, **kw)


def out(cmd, **kw):
    return run(cmd, capture_output=True, text=True, **kw).stdout


# --- RPM headers -----------------------------------------------------------

FIELDS = ["NAME", "EPOCHNUM", "VERSION", "RELEASE", "ARCH", "SUMMARY",
          "DESCRIPTION", "LICENSE", "URL", "BUILDTIME", "SIZE", "SOURCERPM"]
ARRAYS = ["REQUIRENAME", "PROVIDENAME", "OBSOLETENAME", "CONFLICTNAME"]


def header(path):
    """The fields the repository and the package browser need."""
    sep, rec = "\x1f", "\x1e"
    qf = sep.join(f"%{{{f}}}" for f in FIELDS)
    for a in ARRAYS:
        qf += sep + f"[%{{{a}}}{rec}]"
    vals = out(["rpm", "-qp", "--nosignature", "--nodigest", "--qf", qf, str(path)]).split(sep)
    h = dict(zip(FIELDS, vals[:len(FIELDS)]))
    for a, v in zip(ARRAYS, vals[len(FIELDS):]):
        h[a] = sorted({x for x in v.split(rec) if x and not x.startswith("rpmlib(")})
    log_lines = out(["rpm", "-qp", "--nosignature", "--nodigest", "--changelog", str(path)])
    h["CHANGELOG"] = [e.strip() for e in log_lines.split("\n\n") if e.strip()][:5]
    h["FILES"] = out(["rpm", "-qpl", "--nosignature", "--nodigest", str(path)]).splitlines()
    return h


def evr(h):
    e = h["EPOCHNUM"]
    return (f"{e}:" if e not in ("0", "(none)") else "") + f"{h['VERSION']}-{h['RELEASE']}"


def asset_name(path):
    """GitHub renames assets with characters outside this set."""
    return re.sub(r"[^A-Za-z0-9._-]", ".", path.name)


# --- Choosing builds -------------------------------------------------------

def built():
    """Every publishable RPM in the build output, with its header."""
    rpms = {}
    for p in sorted(OUT.glob("*.rpm")):
        if SKIP.search(p.name):
            continue
        h = out(["rpm", "-qp", "--nosignature", "--nodigest", "--qf",
                 "%{NAME}\x1f%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\x1f%{BUILDTIME}", str(p)])
        name, v, t = h.split("\x1f")
        rpms[p] = (name, v, int(t))
    return rpms


def choose_tablet(host, rpms):
    names = sorted({n for n, _, _ in rpms.values()})
    q = out(["ssh", host, "rpm", "-q", "--qf",
             "'%{NAME}|%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\\n'"] + names, check=False)
    installed = dict(l.split("|") for l in q.splitlines() if "|" in l)
    chosen, missing = [], []
    for name in names:
        if name not in installed:
            continue
        match = [p for p, (n, v, _) in rpms.items() if n == name and v == installed[name]]
        if match:
            chosen.append(match[0])
        else:
            missing.append(f"{name} {installed[name]}")
    for m in missing:
        log(f"installed on the tablet but not in the build output, left as it is: {m}")
    skipped = [n for n in names if n not in installed]
    if skipped:
        log("not installed on the tablet, not published: " + " ".join(skipped))
    return chosen


def choose_latest(rpms):
    best = {}
    for p, (n, _, t) in rpms.items():
        if n not in best or t > rpms[best[n]][2]:
            best[n] = p
    return sorted(best.values())


# --- Signing ---------------------------------------------------------------

class Keyring:
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="gts9p-keyring."))
        key = out(["gpg", "--armor", "--export", KEY_ID])
        if "PUBLIC KEY" not in key:
            die(f"no public key {KEY_ID} in this user's GnuPG keyring")
        self.key = key
        (self.dir / "key.asc").write_text(key)
        run(["rpmkeys", "--dbpath", str(self.dir), "--import", str(self.dir / "key.asc")])

    def signed(self, path):
        r = run(["rpmkeys", "--dbpath", str(self.dir), "--checksig", str(path)],
                capture_output=True, text=True, check=False)
        return r.returncode == 0 and "signatures OK" in r.stdout

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def sign(paths):
    if paths:
        log(f"signing {len(paths)} package(s); GnuPG asks for the passphrase")
        run(["rpmsign", "--define", f"_openpgp_sign_id {KEY_ID}",
             "--define", f"_gpg_name {KEY_ID}", "--addsign"] + [str(p) for p in paths])


# --- GitHub release --------------------------------------------------------

def release_assets():
    r = run(["gh", "release", "view", TAG, "-R", GITHUB, "--json", "assets"],
            capture_output=True, text=True, check=False)
    if r.returncode != 0:
        return None
    return {a["name"] for a in json.loads(r.stdout)["assets"]}


def sync_release(cache, dry):
    assets = release_assets()
    local = {p.name for p in cache.glob("*.rpm")}
    if assets is None:
        log(f"creating release {TAG}")
        if not dry:
            run(["gh", "release", "create", TAG, "-R", GITHUB, "--title",
                 f"Fedora {RELEASE} {ARCH} packages", "--notes",
                 f"The RPMs of the Galaxy Tab S9+ port's dnf repository for Fedora {RELEASE} "
                 f"({ARCH}). Install them with dnf, not from here: see {PAGES}/"])
        assets = set()
    upload = sorted(local - assets)
    remove = sorted(a for a in assets - local if a.endswith(".rpm"))
    for name in upload:
        log(f"upload {name}")
    for name in remove:
        log(f"remove after the push: {name}")
    if dry:
        return remove
    if upload:
        run(["gh", "release", "upload", TAG, "-R", GITHUB, "--clobber"] +
            [str(cache / n) for n in upload])
        now = release_assets() or set()
        renamed = [n for n in upload if n not in now]
        if renamed:
            die("GitHub renamed these assets, so the repodata would not find them: " +
                " ".join(renamed))
    return remove


def remove_assets(names):
    """Old builds leave the release only once the repodata that no longer
    lists them is live, so dnf never meets a missing file."""
    for name in names:
        run(["gh", "release", "delete-asset", TAG, name, "-R", GITHUB, "-y"])


# --- Cache of what the repository holds ------------------------------------

def fill_cache(cache):
    """The cache holds the signed RPMs the repository serves; rebuild it from
    the release if this machine has none."""
    cache.mkdir(parents=True, exist_ok=True)
    if any(cache.glob("*.rpm")):
        return
    assets = release_assets()
    if assets:
        log(f"fetching the {len(assets)} published RPMs from the release")
        run(["gh", "release", "download", TAG, "-R", GITHUB, "-p", "*.rpm", "-D", str(cache)])


def prune(cache, headers):
    """Keep the newest KEEP builds of each package."""
    by_name = {}
    for p, h in headers.items():
        by_name.setdefault((h["NAME"], h["ARCH"]), []).append(p)
    for paths in by_name.values():
        paths.sort(key=lambda p: int(headers[p]["BUILDTIME"]), reverse=True)
        for p in paths[KEEP:]:
            log(f"dropping old build {p.name}")
            p.unlink()
            del headers[p]


# --- Repository metadata and web pages -------------------------------------

REPO_FILE = f"""[gts9p]
name=Galaxy Tab S9+ (SM-X810) port - Fedora $releasever
baseurl={PAGES}/fedora/$releasever/$basearch/
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey={PAGES}/RPM-GPG-KEY-gts9p
metadata_expire=6h
# The port's builds of packages Fedora also ships (libcamera, fprintd, ...)
# must win over Fedora's.
priority=10
skip_if_unavailable=True
"""


def write_repodata(cache, dry):
    target = SITE / REPO_PATH
    if dry:
        log(f"would write {target}/repodata")
        return
    target.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="gts9p-repodata."))
    try:
        run(["createrepo_c", "--quiet", "--baseurl", DOWNLOAD, "--outputdir", str(stage),
             "--revision", datetime.datetime.now(datetime.UTC).strftime("%Y%m%d%H%M%S"),
             str(cache)])
        repomd = stage / "repodata/repomd.xml"
        log("signing the repository metadata")
        run(["gpg", "--batch", "--yes", "--local-user", KEY_ID, "--armor",
             "--detach-sign", "--output", str(repomd) + ".asc", str(repomd)])
        shutil.rmtree(target / "repodata", ignore_errors=True)
        shutil.move(str(stage / "repodata"), target / "repodata")
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def write_site(headers, key, dry):
    pkgs = []
    newest = {}
    for p, h in headers.items():
        k = h["NAME"]
        if k not in newest or int(h["BUILDTIME"]) > int(headers[newest[k]]["BUILDTIME"]):
            newest[k] = p
    for p, h in sorted(headers.items(), key=lambda x: (x[1]["NAME"], -int(x[1]["BUILDTIME"]))):
        pkgs.append({
            "name": h["NAME"], "evr": evr(h), "arch": h["ARCH"],
            "summary": h["SUMMARY"], "description": h["DESCRIPTION"],
            "license": h["LICENSE"], "url": "" if h["URL"] == "(none)" else h["URL"],
            "buildtime": int(h["BUILDTIME"]), "installed_size": int(h["SIZE"]),
            "size": p.stat().st_size, "source": h["SOURCERPM"],
            "requires": h["REQUIRENAME"], "provides": h["PROVIDENAME"],
            "obsoletes": h["OBSOLETENAME"], "conflicts": h["CONFLICTNAME"],
            "changelog": h["CHANGELOG"], "files": h["FILES"],
            "download": DOWNLOAD + p.name, "current": newest[h["NAME"]] == p,
        })
    index = {
        "release": RELEASE, "arch": ARCH, "updated": int(datetime.datetime.now().timestamp()),
        "source": "https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus",
        "packages": pkgs,
    }
    if dry:
        log(f"would write the package browser ({len(pkgs)} builds)")
        return
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / f"{REPO_PATH}").mkdir(parents=True, exist_ok=True)
    (SITE / f"{REPO_PATH}/packages.json").write_text(json.dumps(index, indent=1) + "\n")
    repos_file = SITE / "repos.json"
    repos = json.loads(repos_file.read_text()) if repos_file.exists() else []
    repos = [r for r in repos if r["path"] != REPO_PATH]
    repos.append({"release": RELEASE, "arch": ARCH, "path": REPO_PATH})
    repos.sort(key=lambda r: (int(r["release"]), r["arch"]), reverse=True)
    repos_file.write_text(json.dumps(repos, indent=1) + "\n")
    (SITE / "RPM-GPG-KEY-gts9p").write_text(key)
    (SITE / "gts9p.repo").write_text(REPO_FILE)
    (SITE / ".nojekyll").write_text("")
    for f in ("index.html", "style.css", "app.js"):
        shutil.copy(WEB / f, SITE / f)
    readme = (WEB / "README.md").read_text()
    (SITE / "README.md").write_text(readme.replace("@PAGES@", PAGES).replace("@KEY@", KEY_ID))


# --- Main ------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", nargs="+", metavar="PKG", help="build these packages first")
    ap.add_argument("--tablet", default=os.environ.get("GTS9P_TABLET"),
                    help="publish the versions installed on this ssh host")
    ap.add_argument("--latest", action="store_true", help="publish the newest build of each package")
    ap.add_argument("--skip", nargs="+", metavar="NAME", default=[],
                    help="leave these packages as they are in the repository")
    ap.add_argument("--push", action="store_true", help="push the packages repository at the end")
    ap.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    ap.add_argument("rpms", nargs="*", type=Path, help="publish exactly these RPMs")
    a = ap.parse_args()

    for tool in ("rpm", "rpmsign", "createrepo_c", "gpg", "gh", "git"):
        if not shutil.which(tool):
            die(f"{tool} is not installed")
    if not (SITE / ".git").is_dir():
        die(f"no clone of {GITHUB} at {SITE} (set GTS9P_PACKAGES_REPO)")
    if run(["gh", "auth", "status"], capture_output=True, check=False).returncode:
        die("gh is not logged in: run gh auth login")

    if a.build:
        run([str(REPO / "scripts/build-rpms.sh")] + a.build)

    rpms = built()
    if a.rpms:
        chosen = [p.resolve() for p in a.rpms]
    elif a.latest:
        chosen = choose_latest(rpms)
    elif a.tablet:
        chosen = choose_tablet(a.tablet, rpms)
    else:
        die("say what to publish: --tablet HOST (or GTS9P_TABLET), --latest, or RPM files")

    if a.skip:
        names = {p: out(["rpm", "-qp", "--nosignature", "--nodigest", "--qf", "%{NAME}", str(p)])
                 for p in chosen}
        skipped = sorted({n for n in names.values() if n in a.skip})
        chosen = [p for p in chosen if names[p] not in a.skip]
        if skipped:
            log("skipped: " + " ".join(skipped))

    cache = CACHE_ROOT / TAG
    fill_cache(cache)
    keyring = Keyring()
    try:
        # What the repository holds now, by NEVRA.
        current = {}
        for p in cache.glob("*.rpm"):
            current[out(["rpm", "-qp", "--nosignature", "--nodigest", "--qf",
                         "%{NAME}-%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}", str(p)])] = p
        new = []
        for src in chosen:
            key = out(["rpm", "-qp", "--nosignature", "--nodigest", "--qf",
                       "%{NAME}-%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}", str(src)])
            if key in current:
                continue
            dst = cache / asset_name(src)
            log(f"new: {src.name}")
            if not a.dry_run:
                shutil.copy2(src, dst)
                new.append(dst)
        if not new and not a.dry_run:
            log("nothing new to publish")
        unsigned = [p for p in new if not keyring.signed(p)]
        if not a.dry_run:
            sign(unsigned)
            bad = [p.name for p in new if not keyring.signed(p)]
            if bad:
                die("not signed by the repository key: " + " ".join(bad))
        headers = {p: header(p) for p in cache.glob("*.rpm")}
        if not a.dry_run:
            prune(cache, headers)
        stale = sync_release(cache, a.dry_run)
        write_repodata(cache, a.dry_run)
        write_site(headers, keyring.key, a.dry_run)
    finally:
        keyring.close()

    if a.dry_run:
        return
    run(["git", "-C", str(SITE), "add", "-A"])
    if run(["git", "-C", str(SITE), "diff", "--cached", "--quiet"], check=False).returncode == 0:
        log("the packages repository is already up to date")
    else:
        names = ", ".join(sorted({p.name for p in new})) or "metadata"
        msg = f"Publish {len(new)} package(s) for Fedora {RELEASE} {ARCH}\n\n{names}\n"
        run(["git", "-C", str(SITE), "commit", "-q", "-m", msg])
        log("committed to the packages repository")
    if a.push:
        run(["git", "-C", str(SITE), "push", "-q", "origin", "HEAD"])
        log(f"pushed; GitHub Pages updates {PAGES}/ in a minute or two")
        if stale:
            log("waiting 3 minutes for Pages before removing old builds from the release")
            time.sleep(180)
            remove_assets(stale)
    else:
        log(f"not pushed: git -C {SITE} push")
        if stale:
            log("old builds stay in the release until a run with --push removes them")


if __name__ == "__main__":
    main()
