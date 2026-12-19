"""Adapt stored Module 3.2 fields and their display metadata without Qt."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from ascend.models.status import COMPLETED_STATES
from ascend.core.artifacts import ArtifactReference
from ascend.models.case import ASCENDCase
from ascend.visualization.surfaces import ScalarSurface, mask_surface


FIELD_CATALOG = [
    {
        "key": "physical_absorbed_dose_gy", "group": "Physical", "label": "Physical dose",
        "equation": "P(x) = sum_f d_f(x)", "units": "Gy",
        "meaning": "Delivered accumulated physical dose.",
        "exclusions": "Not a biological-effect field.",
    },
    {
        "key": "baseline_lq_survival_fraction", "group": "Baseline", "label": "LQ survival S_LQ",
        "equation": "S_LQ(x) = exp[-alpha P(x)-beta Q(x)]", "units": "fraction",
        "meaning": "Configured local-dose-only LQ survival model.",
        "exclusions": "Not measured survival or a clinical outcome probability.",
    },
    {
        "key": "cumulative_nonlocal_hazard", "group": "Mechanism", "label": "Cumulative mediator exposure H",
        "equation": "H(x) = integral [w_ROS C_ROS + w_cytokine C_cytokine] dt", "units": "dimensionless",
        "meaning": "Time-integrated weighted exposure to the modelled ROS-like and cytokine-like fields. Higher values indicate stronger accumulated modelled signalling.",
        "exclusions": "Not physical dose, measured concentration, toxicity probability or clinical risk. Advanced technical synonym: hazard field.",
    },
    {
        "key": "scaled_nonlocal_exposure", "group": "Mechanism", "label": "Scaled exposure sH",
        "equation": "sH(x)", "units": "log-survival decrement",
        "meaning": "Configured non-local decrement applied to log survival.",
        "exclusions": "Not toxicity, risk or absorbed dose.",
    },
    {
        "key": "nonlocal_survival_multiplier", "group": "Consequence", "label": "Non-local multiplier exp(-sH)",
        "equation": "M_NL(x) = exp[-sH(x)]", "units": "fraction of LQ baseline retained",
        "meaning": "Fraction of baseline LQ survival retained after the configured non-local model.",
        "exclusions": "Not a measured survival fraction or clinical probability.",
    },
    {
        "key": "additional_modelled_survival_reduction_percent", "group": "Consequence",
        "label": "Additional modelled survival reduction relative to LQ",
        "equation": "B_NL(x) = 100[1-exp(-sH(x))]", "units": "% relative to LQ baseline",
        "meaning": "Relative consequence of non-local signalling in the configured model.",
        "exclusions": "Never interpret as toxicity or cell-killing probability.",
    },
    {
        "key": "final_survival_fraction", "group": "Consequence", "label": "Final survival S_final",
        "equation": "S_final(x) = S_LQ(x) exp[-sH(x)]", "units": "fraction",
        "meaning": "Configured LQ baseline plus the no-sink non-local model.",
        "exclusions": "Not measured survival or patient-outcome probability.",
    },
    {
        "key": "additional_model_derived_effect_equivalent_dose_gy", "group": "Consequence",
        "label": "Additional effect-equivalent dose", "equation": "D_eq,final - D_eq,LQ", "units": "Gy-equivalent",
        "meaning": "Dose-equivalent representation of the configured model consequence.",
        "exclusions": "Not delivered or additional physical dose.",
    },
    {
        "key": "baseline_lq_effect_equivalent_dose_gy", "group": "Advanced", "label": "Baseline LQ effect-equivalent dose",
        "equation": "LQ inversion of S_LQ", "units": "Gy-equivalent", "meaning": "Baseline effect-equivalent field.",
        "exclusions": "Not absorbed dose.",
    },
    {
        "key": "biological_effect_equivalent_dose_gy", "group": "Advanced", "label": "Final biological effect-equivalent dose",
        "equation": "LQ inversion of S_final", "units": "Gy-equivalent", "meaning": "Final configured effect-equivalent field.",
        "exclusions": "Not absorbed dose or clinical outcome.",
    },
    {
        "key": "ros_like_concentration", "group": "Advanced", "label": "ROS-like model concentration",
        "equation": "C_ROS(x,t_final)", "units": "model concentration", "meaning": "Final numerical ROS-like mediator state.",
        "exclusions": "Not a measured biomarker concentration.",
    },
    {
        "key": "cytokine_like_concentration", "group": "Advanced", "label": "Cytokine-like model concentration",
        "equation": "C_cytokine(x,t_final)", "units": "model concentration", "meaning": "Final numerical cytokine-like mediator state.",
        "exclusions": "Not a measured biomarker concentration.",
    },
]
FIELD_METADATA = {item["key"]: item for item in FIELD_CATALOG}
FIELD_LABELS = {item["key"]: item["label"] for item in FIELD_CATALOG}
DEFAULT_FIELD = "additional_modelled_survival_reduction_percent"


@dataclass
class Layer32ViewerData:
    """Verified field archive plus stored presentation records."""
    fields: dict[str, np.ndarray]
    oar_masks: list[tuple[str, np.ndarray]]
    edge_profiles: list[dict[str, Any]]
    edge_metrics: list[dict[str, Any]]
    geometry: dict[str, Any]
    gtv_surface: ScalarSurface
    vertex_surface: ScalarSurface
    oar_surfaces: list[tuple[str, ScalarSurface]]
    parameters: dict[str, Any]
    comparison_scenarios: list[dict[str, Any]]
    regional_records: list[dict[str, Any]]


def prepare_layer32_viewer_data(case: ASCENDCase) -> Layer32ViewerData:
    """Load only the hash-verified artifact referenced by the current run."""
    result = case.layer3_2.result or {}
    if case.layer3_2.calculation_status not in COMPLETED_STATES:
        raise ValueError("A current completed Non-local biological modelling run is required.")
    artifact = result.get("artifacts", {})
    path = Path(str(artifact.get("fields_path") or ""))
    if not path.is_file() and case.layer3_2.result_path:
        path = Path(case.layer3_2.result_path).parent / "layer3_2_fields.npz"
    if not ArtifactReference(path, artifact.get("fields_sha256")).verified():
        raise ValueError("Non-local biological modelling field archive is missing or its hash differs.")
    with np.load(path, allow_pickle=False) as archive:
        stored_keys = {
            "physical_absorbed_dose_gy", "baseline_lq_effect_equivalent_dose_gy",
            "biological_effect_equivalent_dose_gy", "additional_model_derived_effect_equivalent_dose_gy",
            "cumulative_nonlocal_hazard", "final_survival_fraction",
            "ros_like_concentration", "cytokine_like_concentration",
        }
        fields = {key: np.asarray(archive[key]) for key in stored_keys}
        for key in FIELD_LABELS:
            if key in archive.files:
                fields[key] = np.asarray(archive[key])
        oar_masks = [
            (str(item.get("oar_name")), np.asarray(archive[str(item["array_key"])], dtype=bool))
            for item in artifact.get("oar_mask_arrays", [])
            if str(item.get("array_key")) in archive.files
        ]
        fields["gtv_mask"] = np.asarray(archive["gtv_mask"], dtype=bool)
        fields["vertex_union_mask"] = np.asarray(archive["vertex_union_mask"], dtype=bool)
    parameters = dict((result.get("model") or {}).get("parameters") or {})
    # Earlier archives omit some display fields. Never replace a stored array.
    scaling = float(parameters.get("nonlocal_scaling", 0.0))
    exposure = np.asarray(fields["cumulative_nonlocal_hazard"], dtype=np.float32)
    fields.setdefault("scaled_nonlocal_exposure", (scaling * exposure).astype(np.float32))
    fields.setdefault("nonlocal_survival_multiplier", np.exp(-fields["scaled_nonlocal_exposure"]).astype(np.float32))
    fields.setdefault(
        "additional_modelled_survival_reduction_percent",
        (100.0 * (1.0 - fields["nonlocal_survival_multiplier"])).astype(np.float32),
    )
    fields.setdefault(
        "baseline_lq_survival_fraction",
        np.clip(
            np.divide(
                fields["final_survival_fraction"], fields["nonlocal_survival_multiplier"],
                out=np.ones_like(fields["final_survival_fraction"], dtype=np.float32),
                where=fields["nonlocal_survival_multiplier"] > 0,
            ), 1.0e-10, 1.0,
        ).astype(np.float32),
    )
    shape = fields["physical_absorbed_dose_gy"].shape
    if any(array.shape != shape for array in fields.values()) or any(mask.shape != shape for _name, mask in oar_masks):
        raise ValueError("Non-local biological modelling viewer arrays do not share one stored crop geometry.")
    geometry = dict((result.get("geometry") or {}).get("model_crop_geometry") or {})
    if not geometry:
        raise ValueError("Non-local biological modelling result does not contain its stored model-crop geometry.")
    return Layer32ViewerData(
        fields, oar_masks, result.get("edge_profiles", []), result.get("edge_metrics", []), geometry,
        mask_surface(fields["gtv_mask"], geometry),
        mask_surface(fields["vertex_union_mask"], geometry),
        [(name, mask_surface(mask, geometry)) for name, mask in oar_masks if mask.any()],
        parameters, list(result.get("comparison_scenarios", [])),
        list(result.get("modelled_regional_exposure_and_consequence", [])),
    )
