# Core Python API

The signatures below come from the Python source. Use the application
controller to manage a saved case and run the layers in order. The
[synthetic walkthrough](../getting-started/EXAMPLE_CASES.md#run-a-synthetic-case) shows the inputs and
expected results of a complete run.

## Application

### `ascend.app.controller`

**`ApplicationController.import_case`**

```python
import_case(self, source_directory: str | Path, case_root: str | Path | None = None) -> ASCENDCase
```

Inventory DICOM headers and initialise a case without running science.

**`ApplicationController.configure`**

```python
configure(self, configuration: CaseConfiguration) -> None
```

Reconcile and save configuration through ordered dependency invalidation.

**`ApplicationController.run_layer1`**

```python
run_layer1(self) -> LayerRun
```

Execute layer1 and return its explicit calculation state and evidence.

**`ApplicationController.run_physical_analysis`**

```python
run_physical_analysis(self) -> tuple[LayerRun, LayerRun]
```

Execute physical analysis and return its explicit calculation state and evidence.

**`ApplicationController.run_layer31`**

```python
run_layer31(self) -> LayerRun
```

Run the gated Layer 3.1 fraction-history radiobiology workflow.

**`ApplicationController.run_layer32`**

```python
run_layer32(self) -> LayerRun
```

Run Layer 3.2 against the current authoritative Layer 3.1 basis.

## Layer 2

### `ascend.layer2.metrics.service`

**`Layer21Service.run`**

```python
run(self, case: ASCENDCase) -> LayerRun
```

Calculate Layer 2.1 from the current validated Layer 1 handoff.

### `ascend.layer2.graph.service`

**`Layer22Service.run`**

```python
run(self, case: ASCENDCase) -> LayerRun
```

Build the nearest-neighbour graph and local midpoint-sphere PVDR.

### `ascend.layer2.graph.dose_gradient`

**`analyse_icru91_dose_gradient`**

```python
analyse_icru91_dose_gradient(
    *,
    case_id: str,
    dose_gy: np.ndarray,
    geometry: GridGeometry,
    prescription_dose_gy: float | None,
    prescription_source: str,
    high_dose_target_volume_cc: float | None,
    number_of_targets: int,
    target_volumes_cc: Sequence[float] = (),
    profile_levels_percent: Sequence[float] = DEFAULT_PROFILE_LEVELS_PERCENT,
    provenance: dict[str, Any] | None = None,
) -> dict[str, Any]
```

Return the whole-grid gradient index, isodose volumes and calculation status.

### `ascend.layer2.graph.saddle_analysis`

**`SaddleConfiguration`**

Set the corridor radii, local sampling radius and support thresholds.

**`analyse_saddle_graph`**

```python
analyse_saddle_graph(
    *,
    case_id: str,
    dose_gy: np.ndarray,
    geometry: GridGeometry,
    gtv_mask: np.ndarray,
    vertex_masks: Sequence[np.ndarray],
    locked_edges: Sequence[dict[str, Any]],
    node_centroids_lps_mm: Sequence[Sequence[float]],
    configuration: SaddleConfiguration | None = None,
    provenance: dict[str, Any] | None = None,
    dose_units: str = "Gy",
) -> dict[str, Any]
```

Attach topographic saddle evidence to the unchanged nearest-neighbour edges.

### `ascend.layer2.graph.result_models`

**`IsodoseVolumePoint`**

Store one isodose threshold, its relative prescription level, its volume and its voxel count.

**`SaddleEdgeResult`**

Store the saddle and midpoint measurements, path geometry, support and validity for one edge and corridor radius.

### `ascend.layer2.graph.exports`

**`write_rows`**

```python
write_rows(path: Path, rows: list[dict[str, Any]]) -> Path | None
```

Write result rows to a CSV and return its path. Return None for an empty row list.

## Layer 3

### `ascend.layer3.history`

**`GateResult`**

Record a gate status, reason and supporting evidence.

**`FractionEvent`**

Record a dose event, including its temporal order, source and geometry.

**`FractionHistory`**

Hold the ordered fraction events and their reconstruction provenance.

**`reconstruct_fraction_history`**

```python
reconstruct_fraction_history(
    configured_components: list[dict[str, Any]],
    treatment_context: TreatmentContext,
) -> FractionHistoryBuild
```

Reconstruct biologically distinct fraction events from validated sources.

### `ascend.layer3.lq.metrics`

**`bed_values`**

```python
bed_values(p_values: np.ndarray, q_values: np.ndarray, alpha_beta_gy: float) -> np.ndarray
```

Handle bed values for the enclosing ASCEND workflow.

**`eqd2_values_from_bed`**

```python
eqd2_values_from_bed(bed: np.ndarray, alpha_beta_gy: float) -> np.ndarray
```

Handle eqd2 values from bed for the enclosing ASCEND workflow.

### `ascend.layer3.lq.service`

**`Layer31Service.run`**

```python
run(self, case: ASCENDCase) -> LayerRun
```

Execute run and return its explicit calculation state and evidence.

### `ascend.layer3.tcp.service`

**`compute_poisson_tcp`**

```python
compute_poisson_tcp(
    survival_field: np.ndarray,
    tumour_mask: np.ndarray,
    voxel_volume_cm3: float,
    clonogen_density_per_cm3: float,
    *,
    phi_repopulation: float = 0.0,
    spatial_partition: dict[str, np.ndarray] | None = None,
    materialise_fields: bool = True,
) -> tuple[dict[str, Any], dict[str, np.ndarray]]
```

Aggregate validated survival into Poisson TCP without recalculating MLQ.

### `ascend.layer3.nonlocal_effect.service`

**`Layer32Service.run`**

```python
run(self, case: ASCENDCase) -> LayerRun
```

Calculate no-uptake fields, graph shifts, spill shells, and OAR summaries.
