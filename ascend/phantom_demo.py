"""Download and verify the public PHPROLRT01 phantom demonstration case."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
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
    destination = download_phantom(args.destination, lambda message: print(message, flush=True))
    print(f"Ready: {destination / 'DICOM'}")
    print(f"Eclipse DVH reference: {destination / 'eclipse_dvh.txt'}")


def download_phantom(destination: Path, progress: Callable[[str], None] | None = None) -> Path:
    """Download the pinned archive and extract it after verifying every part."""
    destination = destination.expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".ascend-download-", dir=destination) as temporary:
        archive = _download_archive(Path(temporary), progress)
        with ZipFile(archive) as bundle:
            for item in bundle.infolist():
                path = PurePosixPath(item.filename)
                if path.is_absolute() or ".." in path.parts or item.is_dir() and not path.parts:
                    raise ValueError(f"Unsafe archive member: {item.filename}")
            bundle.extractall(destination)
        archive.replace(destination / archive.name)
    return destination


def _download_archive(directory: Path, progress: Callable[[str], None] | None) -> Path:
    """Fetch and verify the manifest, its parts, and the assembled archive."""
    with urlopen(f"{BASE_URL}/parts-manifest.json", timeout=60) as response:
        manifest = json.load(response)
    if manifest["sha256"] != ARCHIVE_SHA256:
        raise ValueError("Phantom demo manifest does not match the expected archive")
    archive = directory / manifest["archive"]
    total_hash = hashlib.sha256()
    with archive.open("wb") as output:
        for part in manifest["parts"]:
            part_hash = hashlib.sha256()
            size = 0
            if progress is not None:
                progress(f"Downloading {part['name']}...")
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
    return archive


if __name__ == "__main__":
    main()
