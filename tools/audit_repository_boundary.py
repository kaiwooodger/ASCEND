"""Fail CI when the Git snapshot contains runtime, clinical, secret, or oversized artifacts."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 10 * 1024 * 1024
FORBIDDEN_PARTS = {
    "runs", "test_runs", "ASCEND_CASE", "clinical_data", "patient_data",
    "cohort_data", "retrospective_data", "screenshots", "output", "outputs",
    "deliverables",
}
FORBIDDEN_SUFFIXES = {
    ".dcm", ".dicom", ".npy", ".npz", ".nii", ".mha", ".mhd", ".nrrd",
    ".vti", ".vtp", ".stl", ".ply", ".glb", ".3mf", ".ips", ".p12", ".pfx",
    ".pem", ".key", ".jsonl",
}
FORBIDDEN_FILENAMES = {".env", "ascend_case.json"}
TEXT_SECRET_PATTERN = re.compile(
    r"BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY"
    r"|(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})"
    r"|AKIA[0-9A-Z]{16}"
    r"|(?:api[_-]?key|password|secret)\s*[:=]\s*['\"][^'\"]+",
    re.IGNORECASE,
)
MACHINE_PATH_PATTERN = re.compile(r"/(?:Users|home)/[^/\s]+/")
WINDOWS_HOME_PATTERN = re.compile(r"[A-Za-z]:\\+Users\\+([^\\\s]+)\\+")


def publication_files() -> list[Path]:
    """Return existing tracked and untracked publication candidates."""
    completed = subprocess.run(
        [
            "git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others",
            "--exclude-standard",
        ],
        check=True,
        capture_output=True,
    )
    return [
        path
        for value in completed.stdout.split(b"\0")
        if value and (path := ROOT / value.decode()).is_file()
    ]


def audit() -> list[str]:
    """Return deterministic publication-boundary violations."""
    violations: list[str] = []
    for path in publication_files():
        relative = path.relative_to(ROOT)
        lowered_parts = {part.lower() for part in relative.parts}
        if lowered_parts & {part.lower() for part in FORBIDDEN_PARTS}:
            violations.append(f"forbidden runtime/clinical path: {relative}")
        if (
            path.suffix.lower() in FORBIDDEN_SUFFIXES
            or path.name.lower() in FORBIDDEN_FILENAMES
            or path.name.lower().endswith(".nii.gz")
            or (
                path.name.lower().startswith(".env.")
                and path.name.lower() != ".env.example"
            )
        ):
            violations.append(f"forbidden medical/runtime artifact: {relative}")
        if path.stat().st_size > MAX_BYTES:
            violations.append(f"file exceeds {MAX_BYTES} bytes: {relative}")
        content = path.read_bytes()
        if len(content) >= 132 and content[128:132] == b"DICM":
            violations.append(f"DICOM preamble detected: {relative}")
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if TEXT_SECRET_PATTERN.search(text):
            violations.append(f"possible embedded credential: {relative}")
        windows_home = WINDOWS_HOME_PATTERN.search(text)
        if MACHINE_PATH_PATTERN.search(text) or (
            windows_home is not None and windows_home.group(1).lower() != "runneradmin"
        ):
            violations.append(f"machine-specific home path: {relative}")
    return sorted(set(violations))


def main() -> int:
    """Print violations and return a CI-compatible status code."""
    violations = audit()
    if violations:
        print("Repository publication boundary failed:")
        for violation in violations:
            print(f"- {violation}")
        return 1
    print(
        "Repository publication boundary passed: "
        f"{len(publication_files())} tracked and untracked publication files inspected."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
