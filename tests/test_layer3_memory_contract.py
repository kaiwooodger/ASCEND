"""Verify selective mask loading and reuse of fraction-history arrays.

Identity and immutability assertions detect repeated materialisation that scalar
endpoint comparisons would not reveal."""

from __future__ import annotations

from pathlib import Path
import tempfile

import numpy as np

from ascend.layer3.history import reconstruct_fraction_history
from ascend.layer3.layer1_handoff import load_masks
from ascend.layer3.lq.service import Layer31Service
from ascend.treatment.models import TreatmentContext

from .helpers import synthetic_case


def test_layer1_mask_reader_decodes_only_requested_structures() -> None:
    with tempfile.TemporaryDirectory() as folder:
        case = synthetic_case(Path(folder), include_oar=True)
        result, masks = load_masks(Path(case.layer1.result_path).parent, {"GTV", "ROI_9_Heart"})
        assert result["manifest"]["case_id"] == "SYNTHETIC"
        assert set(masks) == {"GTV", "ROI_9_Heart"}


def test_fraction_history_caches_volume_metadata_hash_and_maximum_field() -> None:
    with tempfile.TemporaryDirectory() as folder:
        case = synthetic_case(Path(folder))
        context = TreatmentContext.from_case(case.configuration, case.layer1.result["manifest"])
        build = reconstruct_fraction_history(Layer31Service._components(case), context)
        assert build.history is not None
        history = build.history
        first_event = history.events[0]
        assert first_event.metadata() is first_event.metadata()
        assert history.history_hash is history.history_hash
        maximum = history.maximum_fraction_dose_field
        assert maximum is history.maximum_fraction_dose_field
        assert maximum.dtype == np.float32
        assert not maximum.flags.writeable
