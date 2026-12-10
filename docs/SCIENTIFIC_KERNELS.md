# Scientific kernel reference

The four protected modules are in `ascend/scientific/legacy`. The source
integrity test verifies their recorded SHA-256 hashes. This reference maps
the calculations to the functions that implement them.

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
