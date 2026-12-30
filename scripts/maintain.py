#!/usr/bin/env python3
"""Shared local and CI entry points for data and Pages maintenance."""

import argparse
import filecmp
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_pages import readback as check_published_site, site_manifest

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "vehicle-names-database"
DIST = DATABASE / "dist"
DATA_SCRIPTS = DATABASE / "scripts"
DIST_FILES = ("vehicle-names-database.json", "vehicle-names-database.md")


def run_python(script: Path, *args: Path | str) -> None:
    subprocess.run([sys.executable, str(script), *map(str, args)], check=True)


def build_data(destination: Path) -> None:
    run_python(DATA_SCRIPTS / "validate.py")
    run_python(DATA_SCRIPTS / "build.py", "--out-dir", destination)


def require_synced_dist(generated: Path) -> None:
    stale = [name for name in DIST_FILES
             if not (DIST / name).is_file()
             or not filecmp.cmp(generated / name, DIST / name, shallow=False)]
    if stale:
        raise RuntimeError(
            f"dist/ is missing or out of sync: {', '.join(stale)}. "
            "Run python3 scripts/maintain.py refresh-data and review the diff."
        )
    print("OK  dist/ matches data/", flush=True)


def check_data() -> None:
    with tempfile.TemporaryDirectory() as directory:
        generated = Path(directory)
        build_data(generated)
        require_synced_dist(generated)


def refresh_data() -> None:
    with tempfile.TemporaryDirectory(dir=DATABASE) as directory:
        generated = Path(directory)
        build_data(generated)
        DIST.mkdir(exist_ok=True)
        for name in DIST_FILES:
            (generated / name).replace(DIST / name)
    print(f"OK  rebuilt {DIST}", flush=True)


def prepare_site(staging: Path) -> Path:
    generated = staging / "dist"
    build_data(generated)
    require_synced_dist(generated)
    for name in ("app.js", "promotion.js"):
        subprocess.run(["node", "--check", str(ROOT / "website" / name)], check=True)

    site = staging / "site"
    shutil.copytree(ROOT / "website", site)
    data = site / "data"
    data.mkdir(exist_ok=True)
    full = data / DIST_FILES[0]
    shutil.copyfile(generated / DIST_FILES[0], full)
    run_python(DATA_SCRIPTS / "build_pages_preview.py", full, data / "vehicle-names-preview.json")
    run_python(ROOT / "scripts" / "build_pages_languages.py", site)

    return site


def build_site() -> None:
    destination = ROOT / "_site"
    if destination.is_symlink() or (destination.exists() and not destination.is_dir()):
        raise RuntimeError(f"Expected a regular preview directory: {destination}")

    with tempfile.TemporaryDirectory(prefix=".site-build-", dir=ROOT) as directory:
        staging = Path(directory)
        site = prepare_site(staging)

        # Only replace the regenerable preview after every build step succeeds.
        previous = staging / "previous"
        try:
            if destination.exists():
                destination.rename(previous)
            site.rename(destination)
        except BaseException:
            if previous.exists() and not destination.exists():
                previous.rename(destination)
            raise
    print(f"OK  built {destination}", flush=True)


def readback_site() -> None:
    with tempfile.TemporaryDirectory(prefix="vehicle-readback-") as directory:
        site = prepare_site(Path(directory))
        if not check_published_site(site_manifest(site)):
            raise RuntimeError("Public Pages readback did not match the verified site")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check-data", help="Validate data and compare dist/ without modifying it")
    commands.add_parser("refresh-data", help="Validate and regenerate the two dist/ files")
    commands.add_parser("build-site", help="Check data and JavaScript, then regenerate _site/")
    commands.add_parser("readback", help="Build a temporary verified site and check the public website")
    command = parser.parse_args().command
    try:
        {"check-data": check_data, "refresh-data": refresh_data,
         "build-site": build_site, "readback": readback_site}[command]()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
