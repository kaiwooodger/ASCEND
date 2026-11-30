"""Download and verify the public PHPROLRT01 phantom demonstration case."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from zipfile import ZipFile


DATA_COMMIT = "b1f03775cd611ae509e0bc5fa64237e5c3b0d03b"
BASE_URL = (
    "https://raw.githubusercontent.com/kaiwooodger/ASCEND/"
    f"{DATA_COMMIT}/phantom-demo"
)
ARCHIVE_SHA256 = "d02f052d4ac856db0e41ca739f4e5bfc64e1d0320bda8f6cbc9116d4a2df4eb6"


def main() -> None:
    """Assemble verified archive parts and extract the DICOM-RT demo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", nargs="?", type=Path, default=Path("../ascend-phantom-demo"),
        help="directory for the extracted case (default: ../ascend-phantom-demo)",
    )
    args = parser.parse_args()
    destination = args.destination.expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)

    with urlopen(f"{BASE_URL}/parts-manifest.json", timeout=60) as response:
        manifest = json.load(response)
    if manifest["sha256"] != ARCHIVE_SHA256:
        raise ValueError("Phantom demo manifest does not match the expected archive")
    archive = destination / manifest["archive"]
    total_hash = hashlib.sha256()
    with archive.open("wb") as output:
        for part in manifest["parts"]:
            part_hash = hashlib.sha256()
            size = 0
            print(f"Downloading {part['name']}...", flush=True)
            with urlopen(f"{BASE_URL}/{part['name']}", timeout=120) as response:
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
                    part_hash.update(chunk)
                    total_hash.update(chunk)
                    size += len(chunk)
            if size != part["size"] or part_hash.hexdigest() != part["sha256"]:
                raise ValueError(f"Phantom demo archive segment failed verification: {part['name']}")
    if archive.stat().st_size != manifest["size"] or total_hash.hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Phantom demo archive failed SHA-256 verification")
    with ZipFile(archive) as bundle:
        for item in bundle.infolist():
            path = PurePosixPath(item.filename)
            if path.is_absolute() or ".." in path.parts or item.is_dir() and not path.parts:
                raise ValueError(f"Unsafe archive member: {item.filename}")
        bundle.extractall(destination)
    print(f"Ready: {destination / 'DICOM'}")
    print(f"Eclipse DVH reference: {destination / 'eclipse_dvh.txt'}")


if __name__ == "__main__":
    main()
