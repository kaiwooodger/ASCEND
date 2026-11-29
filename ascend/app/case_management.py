"""DICOM selection helpers for the application facade; no scientific calculations.

Names are initial suggestions only. Persisted structure identity always uses the
RTSTRUCT SOP Instance UID and ROI number. Header reads do not decode dose data.
"""
from __future__ import annotations

import re
from typing import Any

import pydicom

from ascend.dicom.roi import resolve_name


def normalise_roi_name(value: str) -> str:
    """Create the existing display-name heuristic key; ROI identity remains authoritative."""
    return re.sub(r"[^A-Z0-9]", "", value.upper())



def suggest_structure_roles(rtstruct_path: str | None) -> dict[str, str | list[str]]:
    """Propose conservative display-name mappings for initial configuration.

    These name heuristics are a convenience only.  ``bindings_from_roles``
    immediately resolves accepted names to RTSTRUCT SOP UID plus ROI number,
    which becomes the authoritative persisted identity.
    """
    if not rtstruct_path:
        return {}
    dataset = pydicom.dcmread(rtstruct_path, stop_before_pixels=True)
    names = [str(item.ROIName) for item in getattr(dataset, "StructureSetROISequence", [])]
    indexed: dict[str, list[str]] = {}
    for name in names:
        indexed.setdefault(normalise_roi_name(name), []).append(name)

    def first(candidates: list[str]) -> str | None:
        """Select the first unambiguous candidate; never choose between duplicate identities."""
        # Automatic name heuristics must never choose between two ROI
        # identities that normalise to the same candidate.
        return next((indexed[key][0] for key in candidates if len(indexed.get(key, [])) == 1), None)

    roles: dict[str, str | list[str]] = {}
    for role, candidates in {
        "GTV": ["GTV", "GTVPRIMARY", "GTVP", "LRTGTV", "CTV"],
        "T_L": ["PTVLOW", "PTV2000", "PTV1", "PTV"],
        "VTV_H": ["VTVH", "ALLVERTICES", "HIGHDENSITYCTV"],
        "VTV_L": ["VTVL", "ALLVALLEYS"],
    }.items():
        selected = first(candidates)
        if selected:
            roles[role] = selected
    individuals = sorted(name for name in names if re.fullmatch(r"VTVH[_ -]?\d+", name, re.I))
    if individuals:
        roles["VTV_H_individual"] = individuals
    return roles



def referenced_series_uids(rtstruct_path: str) -> set[str]:
    """Read referenced planning series UIDs without decoding image pixels."""
    dataset = pydicom.dcmread(rtstruct_path, stop_before_pixels=True)
    found: set[str] = set()
    for frame in getattr(dataset, "ReferencedFrameOfReferenceSequence", []):
        for study in getattr(frame, "RTReferencedStudySequence", []):
            for series in getattr(study, "RTReferencedSeriesSequence", []):
                uid = str(getattr(series, "SeriesInstanceUID", ""))
                if uid:
                    found.add(uid)
    return found



def select_image_series(inventory: dict[str, Any], rtstruct_path: str) -> list[str]:
    """Choose referenced CT images or a unique series; raise on unresolved ambiguity."""
    images = inventory.get("objects", {}).get("CT", [])
    if not images:
        return []
    referenced = referenced_series_uids(rtstruct_path)
    matching = [item["path"] for item in images if item.get("series_instance_uid") in referenced]
    if matching:
        return matching
    groups: dict[str, list[str]] = {}
    for item in images:
        groups.setdefault(item.get("series_instance_uid") or "UNIDENTIFIED", []).append(item["path"])
    if len(groups) == 1:
        return next(iter(groups.values()))
    raise ValueError(
        f"Ambiguous planning images: found {len(groups)} CT series and none matched the RTSTRUCT reference. "
        "Select a directory containing one complete DICOM-RT case."
    )



def bindings_from_roles(rtstruct_path: str, roles: dict[str, str | list[str]]) -> dict[str, Any]:
    """Resolve display-name roles to RTSTRUCT UID/ROI-number bindings or propagate ambiguity."""
    dataset = pydicom.dcmread(rtstruct_path, stop_before_pixels=True)
    bindings: dict[str, Any] = {}
    for role, configured in roles.items():
        bindings[role] = (
            [resolve_name(dataset, name) for name in configured]
            if isinstance(configured, list) else resolve_name(dataset, configured)
        )
    return bindings

