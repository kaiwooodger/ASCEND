# Mathematical methods and implementation

Read the [verification evidence and limitations](VALIDATION_STATUS.md) alongside the equations. Start with [dosimetric metrics](LAYER21_SUPPORTING_OUTPUTS.md) and [spatial peak-to-valley dose ratio](LAYER22_SPATIAL_PVDR.md), then review [biological dose](LAYER31_LQ_BED_EQD2.md) and [non-local modelling](LAYER32_NONLOCAL_EFFECT.md).

The four protected modules are in `ascend/scientific/legacy`. The source
integrity test verifies their recorded SHA-256 hashes. This reference maps
the calculations to the functions that implement them.

## Equation-to-code map

Paths below are relative to `ascend/` and `tests/`. All arrays use the native
grid unless explicitly labelled as display data. Run the worked examples with
`python -m pytest -q --doctest-modules ascend/layer3/lq/metrics.py ascend/layer3/response/mlq.py ascend/visualization/surfaces.py`.

| Quantity and assumptions | Implementation | Regression tests |
| --- | --- | --- |
| Same-event doses sum before squaring. Two 5 Gy components give Q = 100 Gy² together or 50 Gy² separately. | `layer3/history.py` → `_group_events`, `layer3/lq/basis.py` → `_accumulate_pq` | `test_layer31_fraction_event_upgrade.py` |
| BED = P + Q/r, EQD2 = BED/(1 + 2/r), r = α/β in Gy. For 30 × 2 Gy and r = 10 Gy the results are 72 and 60 Gy. | `layer3/lq/metrics.py` → `bed_values`, `eqd2_values_from_bed` | `test_layer31_lq.py` |
| Coverage compares each voxel against a fraction of the biological prescription. | `layer3/lq/biological_metrics.py` → `_biological_prescription_threshold`, `_coverage_metric` | `test_layer31_lq.py` |
| S = exp(−αd − βG(z)d²), G(0) = 1 | `layer3/response/mlq.py` → `mlq_survival`, `lea_catcheside_factor` | `test_layer31_response.py` |
| ln TCP = −Σ ρ V Sᵢ exp(φ). Log values survive probability underflow. | `layer3/tcp/service.py` → `compute_poisson_tcp` | `test_layer31d_tcp.py` |
| GI = V(D ≥ Rx/2) / V(D ≥ Rx) | `layer2/graph/dose_gradient.py` → `analyse_icru91_dose_gradient` | `test_layer22_extensions.py` |
| Saddle = maximum path minimum within the eligible corridor | `layer2/graph/saddle_analysis.py` → `_widest_path` | `test_layer22_extensions.py` |
| Display threshold H = −ln(1 − p/100)/s | `visualization/surfaces.py` → `equivalent_exposure_h` | `test_layer32_nonlocal.py` |

## Protected source digests

The following SHA-256 values cover the original bytes. The function tables below
explain the snapshots without modifying their source. Run `python -m pytest -q tests/test_source_integrity.py` to verify them.

| Snapshot | SHA-256 |
| --- | --- |
| `layer22_reference_validated.py` | `3e262d5e2c9bdcebbc6aed0fd14aba2eac286e8d03e833c87f312f4d239d7ae4` |
| `layer21_validated.py` | `4ddfa7eef71118db8edb40eba7331c3ee70a07021cd5386caf6f5f7c00cb3621` |
| `layer1_validated.py` | `dfa1d6ba3e9ba4d49390b962e1cb04716a65a8d70320d37b729e86ec29c1c490` |
| `layer22_validated.py` | `2a45da69f21428078ec227fb69e0175168f0528d39432bdc60a3724b313eeb24` |

## `layer1_validated.py`

| Function | Calculation |
| --- | --- |
| `dose_geometry`, `patient_to_grid` | Project positions onto the DICOM row, column and slice axes to locate dose samples. |
| `masks_from_struct`, `polygon_fill` | Rasterise CT contours with a voxel-centre half-open XOR rule and transfer the masks to the dose grid by nearest neighbour. |
| `voxel_volume_cc` | Row spacing × column spacing × median absolute frame spacing, divided by 1,000 to convert mm³ to cm³. |
| `dp`, `independent_metrics` | `Dp` is the `(100 − p)` percentile using the higher sample. Mean dose averages the masked voxels. Sampled volume is voxel count × voxel volume. |
| `fractionation`, `validate` | Check fractionation evidence and assemble the identity, geometry, TPS agreement and eligibility results. |

## `layer21_validated.py`

`analyse` reports the six primary metrics. `coverage` measures the volume at
or above the threshold.

| Metric | Calculation |
| --- | --- |
| Peripheral coverage | Percentage of the low-dose target receiving at least 95% of `Rx_L`. |
| High-dose coverage | Percentage of the high-dose vertex volume receiving at least 95% of `Rx_H`. |
| High-dose volume fraction | 100 × high-dose vertex volume / GTV volume. `common_volume_basis` selects the shared volume basis. |
| Mean peak dose | Mean dose in the high-dose vertex mask. |
| Mean valley dose | Mean dose in the eligible planned low-dose valley mask. |
| Structure-based PVDR | Mean peak dose / mean valley dose. |

`protocol_native` evaluates the separate configured protocol endpoints.

## `layer22_validated.py`

| Function | Calculation |
| --- | --- |
| `prepare_vertices`, `physical_centroid` | Identify vertex masks and average voxel positions in patient coordinates. |
| `nearest_neighbour_edges` | Connect nearest centroids by Euclidean distance, including ties. |
| `sphere_values` | Sample the native dose inside the midpoint sphere and GTV, excluding vertex voxels. |
| `analyse` | Divide the average of the two peak D50 values by the local valley D50 and report the median and interquartile range of valid edge ratios. |

## `layer22_reference_validated.py`

| Function | Calculation |
| --- | --- |
| `roi_mask`, `grid_centroid_to_patient` | Build the reference ROI mask and locate its centroid in patient coordinates. |
| `nearest_tie_edges`, `gabriel_edges`, `mutual_knn_edges` | Build the primary nearest-neighbour graph and alternative graphs for robustness checks. |
| `evaluate` | Calculate peak D50, local valley D50 and their edge ratio, then summarise the edge distribution. |
| `independent_evaluate`, `summary_comparison` | Calculate the reference quantities independently and compare the summaries. |
| `robustness`, `valley_voxel_sensitivity` | Recalculate under changed sampling conditions and support thresholds. |

The gradient and saddle extensions are implemented in
`ascend.layer2.graph.dose_gradient` and `ascend.layer2.graph.saddle_analysis`.
See [Layer 2.2 methods](LAYER22_SPATIAL_PVDR.md).
