"""Resolve the primary Layer 1 masks sampled by a configured Module 3 run."""

from __future__ import annotations

from typing import Any

from ascend.dicom.roi import identity_key


def selected_module3_mask_keys(case: Any, layer1: dict[str, Any]) -> set[str]:
    """Include target roles, regional masks, identity-bound tissue ROIs and OARs."""
    keys: set[str] = set()
    for value in case.effective_structure_roles.values():
        if isinstance(value, str):
            keys.add(value)
        elif isinstance(value, list):
            keys.update(str(item) for item in value)
    inventory = layer1.get("manifest", {}).get("roi_inventory", [])
    canonical_by_identity = {
        identity_key(item["roi_identity"]): str(item.get("canonical_mapping") or "")
        for item in inventory
        if item.get("roi_identity") and item.get("canonical_mapping")
    }
    identities = [item.get("roi_identity") for item in case.configuration.layer31_roi_parameters]
    identities.extend(case.configuration.layer31c_oar_rois)
    for identity in identities:
        if isinstance(identity, dict):
            canonical = canonical_by_identity.get(identity_key(identity))
            if canonical:
                keys.add(canonical)
    return keys
