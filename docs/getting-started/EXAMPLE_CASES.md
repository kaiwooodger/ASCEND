# Quick start and phantom demonstration

[Install ASCEND](INSTALLATION.md) before starting either example.

Use the [phantom demo](#phprolrt01-phantom-demo) to practise DICOM and DVH
import. Use the [synthetic case](#run-a-synthetic-case) to run Modules 1–3
and compare the results with expected values.

## PHPROLRT01 phantom demo

This example lets a new user practise the ASCEND import workflow with a non-patient phantom export. It contains 164 CT images, one RTSTRUCT (contours), one RTPLAN (treatment plan), one RTDOSE (dose grid), and an Eclipse cumulative-DVH (dose-volume histogram) text export. The bundle is stored in the [ASCEND repository data branch](https://github.com/kaiwooodger/ASCEND/tree/data/phprolrt01-phantom-v1/phantom-demo). The download script verifies each archive part and the assembled ZIP by SHA-256 before extraction.

The source export's identifying metadata, staff and institution fields, private DICOM tags, dates, and UIDs were replaced for public distribution. CT and RTDOSE pixel bytes were preserved. This is research demonstration data, not a clinical case or an external validation standard.

### Windows installer workflow

Use the [Windows workstation installation checklist](INSTALLATION.md#windows-x64-installer) to download, verify, and install ASCEND.
Open ASCEND from the Start menu, select **Import DICOM → Download phantom demo**,
and choose a writable parent folder. ASCEND downloads and verifies the case,
then fills the DICOM and Eclipse file paths in a fresh session. Select
**Import case** and check the DICOM and Eclipse details below.

### 1. Install ASCEND from a Python wheel

Install the wheel into a Python 3.11 or 3.12 virtual environment using the
[installation guide](INSTALLATION.md#python-wheel). Run the commands below from
a writable working directory with that environment active.

### 2. Download the phantom case

```bash
ascend-download-phantom ./ascend-phantom-demo
```

For older wheels that predate this command, run
`python tools/download_phantom_demo.py ./ascend-phantom-demo` from a source
checkout. Allow approximately 300 MB of free space for the 47 MB archive
and extracted DICOM files. The verified archive SHA-256 is
`d02f052d4ac856db0e41ca739f4e5bfc64e1d0320bda8f6cbc9116d4a2df4eb6`.

### 3. Open and inspect the case

```bash
ascend gui
```

1. Open **Import DICOM**. Select `ascend-phantom-demo/DICOM` with **Browse**. Enter `PHPROLRT01-demo` as the **Case storage name**, then select **Import case**.
2. Confirm that ASCEND reports 164 CT images, one RTSTRUCT, one RTPLAN, and one RTDOSE. One complete RTDOSE → RTPLAN → RTSTRUCT → CT chain should be selected. The plan label is `Lattice_LLU2`.
3. Under **Eclipse DVH references**, select `ascend-phantom-demo/eclipse_dvh.txt` with **Browse Eclipse file**. The export contains nine structures and D2% and D95% endpoints. Check the displayed patient ID `PHPROLRT01` and plan label against the selected DICOM chain.
4. Inspect the imported structure names and chain details. ASCEND stores the imported case automatically; use **Open ASCEND case** to return to it later.

### What this demo establishes

The exercise checks installation, GUI launch, DICOM discovery, relationship selection, and TPS DVH import on one phantom case. The RTPLAN is marked **unapproved**. The RTSTRUCT has no GTV ROI, and the export does not independently establish both ASCEND prescription values `Rx_L` and `Rx_H`. Do not relabel CTV as GTV or invent prescriptions to force a complete Layer 1 or downstream run. Use the [synthetic smoke test](SMOKE_TEST.md) for automated installation checks and a characterised research case for a full scientific workflow. Current evidence and interpretation limits are recorded in [validation status](../science/VALIDATION_STATUS.md).

## Run a synthetic case

Use this example from an environment with ASCEND installed. It generates a CT series,
RTSTRUCT, RTPLAN, RTDOSE, a matching DVH endpoint CSV and a treatment
configuration. The case has four individual vertices on a 1 mm dose grid.
Use a fresh output directory for each run. The input and model parameters are
synthetic.

Save the following as `run_synthetic.py` outside the checkout and run
`python /path/to/run_synthetic.py` from the activated environment.

```python
import json
from pathlib import Path

from ascend.app.controller import ApplicationController
from ascend.models.config import CaseConfiguration
from ascend.validation.anisotropic import ANISOTROPIC_GRIDS
from ascend.validation.anisotropic.fixtures import write_dicom_fixture

root = (Path.cwd() / "ascend-synthetic").resolve()
root.mkdir()
source = write_dicom_fixture(root / "dicom", ANISOTROPIC_GRIDS[0])
config_path = source / "validation_config.json"
config = CaseConfiguration.from_dict(json.loads(config_path.read_text()))
config.fractionation = {"fractions": 1}

controller = ApplicationController()
case = controller.import_case(source, root / "case")
controller.configure(config)

def check(run):
    print(run.layer, run.calculation_status, run.error or "")
    if run.calculation_status not in {"completed", "completed_with_warnings"}:
        raise RuntimeError(f"{run.layer}: {run.error}")

check(controller.run_layer1())
gtv = next(
    roi for roi in case.layer1.result["manifest"]["roi_inventory"]
    if roi["original_name"] == "GTV"
)
config = CaseConfiguration.from_dict(case.configuration.to_dict())
config.layer31_roi_parameters = [{
    "roi_identity": gtv["roi_identity"],
    "alpha_beta_gy": 10.0,
    "parameter_source": "synthetic example",
    "parameter_source_type": "configured_reference",
    "parameter_set_version": "example-v1",
    "assignment_method": "synthetic ROI lookup",
}]
mlq = {
    "parameter_source": "synthetic example",
    "model_source": "synthetic reference equation",
    "alpha_per_gy": 0.3,
    "beta_per_gy2": 0.03,
    "delta_per_gy": 0.02,
    "repair_half_time": 0.5,
    "treatment_delivery_time": 0.2,
    "time_unit": "hours",
}
config.layer31_mlq_tumour_parameters = dict(mlq, parameter_set_id="example-tumour")
config.layer31_mlq_normal_parameters = dict(mlq, parameter_set_id="example-normal")
config.layer32_enabled = True
config.layer32_parameters = {
    "pde_steps": 12,
    "history_interval_steps": 4,
    "model_grid_target_spacing_mm": 2.0,
    "model_domain_margin_mm": 30.0,
}
controller.configure(config)

check(controller.run_layer21())
check(controller.run_layer22())
check(controller.run_layer31())
check(controller.run_layer32())
print(case.root / "ascend_case.json")
```

The CSV case ID matches the DICOM Patient ID. Its synthetic D2 and D95 values
exercise the import and warnings. For analysis of a TPS export, use the actual
endpoints and identifiers described in the [DVH import guide](../workflows/ECLIPSE_DVH_IMPORT.md).
The treatment configuration supplies 10 Gy for `Rx_L` and 20 Gy for `Rx_H`,
each in one fraction. After Layer 1, the script looks up the GTV by name and
stores its RTSTRUCT SOP Instance UID and ROI number in the saved case. The
MLQ tumour and normal-tissue sets are separate from this α/β assignment.

Layer 1 may warn that prescription and fractionation are unresolved because
the synthetic RTPLAN lacks a fraction group. For the downstream workflow,
check the prescriptions in the saved configuration and the actual Layer 3.1
status. Check each branch separately if the layer completes with warnings.

Expect Layer 2.2 to complete and the other layers to complete with warnings.
Compare the following values with an absolute tolerance of `0.000001`
in the units shown. Compare the vertex count exactly.

| Output | Expected |
| --- | ---: |
| Vertex count | 4 |
| Mean peak dose | 20 Gy |
| Mean valley dose | 5 Gy |
| Structure-based PVDR | 4 |
| Midpoint plan iPVDR | 2 |
| Tumour MLQ EUD | 9.6302585 Gy |
| Mean tumour MLQ survival fraction | 0.0050807171 |

The example leaves the OAR comparison and TCP without the required OAR
selection and clonogen density. Check those branch statuses in Layer 3.1.

### Open the case in the workstation

The screenshots below show the completed synthetic case in ASCEND 2.4.2.

#### Module 1 · DICOM and DVH

1. Start `ascend gui`. On **Import DICOM**, select **Open ASCEND case**
   and open `ascend-synthetic/case/ascend_case.json`.
2. Check the DICOM chain and the generated `tps_dvh.csv` under **Eclipse DVH
   references**. For a fresh import, use **Browse Eclipse file** to select the
   CSV after choosing the DICOM chain.

![Module 1 showing the synthetic DICOM chain and selected tps_dvh.csv](../figures/synthetic-walkthrough/01-import.png)

In **Configure treatment**, check both prescriptions and the fraction count.
In **Map structures**, check `PTVLOW` and the four individual `VTVH_0*` ROIs.

In **Validate data**, expand **Validation findings**. The fixture is
unapproved and produces a TPS agreement warning. The top-level validation
result is WARN and the case is eligible for dosimetry.

![Module 1 validation findings and dosimetry eligibility for the synthetic case](../figures/synthetic-walkthrough/02-validation.png)

#### Module 2 · Dosimetry and spatial PVDR

On **Physical dose metrics**, select **Run complete dosimetry analysis**.
The summary cards show 100% coverage for both targets, mean peak dose of
20 Gy, mean valley dose of 5 Gy, and a structure-based PVDR of 4.

![Module 2 physical-dose metric cards for the synthetic case](../figures/synthetic-walkthrough/03-physical-metrics.png)

In **Individual vertex QA**, select **Hover graph overview**. The graph shows
four vertices and four edges. Its median iPVDR is 2.000. Each edge uses a
20 Gy peak and a 10 Gy local midpoint valley. The 5 Gy valley in the
physical metrics comes from the planned `VTVL` structure.

![Four-vertex spatial PVDR graph with a median edge ratio of 2.000](../figures/synthetic-walkthrough/04-spatial-pvdr.png)

The **ICRU 91 dose gradient** and **Saddle graphs** tabs show the corresponding
extensions. See [Layer 2.2 methods](../science/LAYER22_SPATIAL_PVDR.md) for the equations
and sampling rules.

#### Module 3 · MLQ and the non-local model

Open **Radiobiological response** and select **Run complete Radiobiological
response modelling**. On **14 Whole-tumour SF / EUD**, check mean tumour
survival of approximately 0.005081 and tumour EUD of approximately 9.6303 Gy.
The spatial BED/EQD2 table uses the GTV α/β assignment. The MLQ calculation
uses the tumour model parameters and the reconstructed fraction event.
See [Layer 3.1 methods](../science/LAYER31_LQ_BED_EQD2.md).

![Whole-tumour MLQ survival and EUD alongside the spatial BED and EQD2 results](../figures/synthetic-walkthrough/05-mlq-response.png)

Open **Non-local biological model**. Check that the option is enabled and
that the settings show 12 solver steps and 2 mm model-grid spacing. Select
**Run Non-local biological modelling** to refresh the result. The viewer
opens with **Build / refresh 3D biological field viewer**.

![The enabled non-local biological model and synthetic solver settings](../figures/synthetic-walkthrough/06-nonlocal.png)

### Check numerical reproducibility

The cross-platform reference uses a separate synthetic geometry. Run the
following from the checkout to write a local report.

```bash
python -m tests.cross_platform_report ascend-synthetic/scientific-local.json
```

Compare its `reference_geometry` and `metrics` with
[cross_platform_expected.json](https://github.com/kaiwooodger/ASCEND/blob/main/validation/synthetic_reference_cases/cross_platform_expected.json).
The reference includes four vertices, physical iPVDR of 4 and GTV D95 of
5 Gy. Each scalar has an absolute and a relative tolerance. The hosted CI
comparator requires reports from all six operating-system and Python
combinations.
