# Using ASCEND as a medical physicist

[Download this guide as PDF](pdf/docs/MEDICAL_PHYSICIST_GUIDE.pdf).

ASCEND is a desktop research workstation for DICOM-RT validation, lattice radiotherapy dosimetry, and model-dependent radiobiology. It imports treatment-planning evidence; it does not create or approve a treatment plan. Use an approved environment for patient data and keep case files outside the source checkout.

## Install ASCEND on a Windows workstation

The Windows x64 installer bundles Python and installs ASCEND for the current user. Use the same procedure on each workstation where you need ASCEND.

1. On the destination workstation, download the [ASCEND 2.4.4 Windows x64 installer](https://github.com/kaiwooodger/ASCEND/releases/download/v2.4.4-retrospective/ASCEND-2.4.4-Windows-x64-Setup.exe). You can also download the installer on another computer and transfer it using your organisation's approved method.
2. Verify the downloaded file against `SHA256SUMS.txt` from the [same GitHub release](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective). Use the PowerShell command below.
3. Run the installer, complete Setup, then open **ASCEND** from the Windows Start menu. Administrator privileges are normally unnecessary. The installer is unsigned, so Windows SmartScreen may flag it. If hospital workstation policy blocks Setup, contact your local IT team for the approved installation route.

In PowerShell, from the folder containing the installer, run:

```powershell
Get-FileHash .\ASCEND-2.4.4-Windows-x64-Setup.exe -Algorithm SHA256
```

Compare the displayed hash with the entry for the `.exe` in `SHA256SUMS.txt`.

For macOS, Linux, or a Python-managed installation, use the [Python wheel instructions](https://github.com/kaiwooodger/ASCEND#python-wheel). The wheel requires Python 3.11 or 3.12 and a graphical desktop session.

## Check the workstation with the public phantom

1. Open **ASCEND → Import DICOM → Download phantom demo**. Choose a writable parent folder with about 300 MB of free space. The workstation needs internet access for this download.
2. In a fresh ASCEND session, the verified download fills the DICOM and Eclipse DVH paths. Select **Import case**.
3. Confirm 164 CT images, one RTSTRUCT, one RTPLAN, one RTDOSE, and one complete DICOM chain. The plan label is `Lattice_LLU2` and the phantom ID is `PHPROLRT01`.

The public phantom checks that the workstation can launch and import DICOM-RT and Eclipse DVH data. Use the [phantom walkthrough](EXAMPLE_CASES.md#phprolrt01-phantom-demo) for expected findings and the limits of this exercise.

## What to have ready

| Input | What to check before import |
|---|---|
| Planning CT | The full image series used by the selected RTSTRUCT, not a single slice. |
| RTSTRUCT | Contours for the target and other structures you intend to analyse. |
| RTPLAN and RTDOSE | The intended plan and dose export. Check that the dose represents the component or course you will configure. |
| Eclipse DVH reference | A cumulative DVH `.txt` export (one file or a folder) or the supported endpoint `.csv`. Every imported structure needs D2% and D95%. |
| Treatment details | Peripheral and high-dose prescription values, their sources, number of fractions, and treatment/dose context. Do not derive prescriptions from the dose maximum. |

Keep the DICOM and DVH exports from the same patient and plan together. ASCEND resolves the DICOM relationship chain; verify its selection in the workstation before proceeding.

## Generate a synthetic case from a source checkout

If you have the ASCEND source checkout and an active Python environment, you can generate a smaller case for import practice.

Generate a non-clinical DICOM-RT example outside the checkout:

```bash
python benchmarks/generate_eclipse_fixture.py ../ascend-practice/dicom --profile small
./run_ascend.py
```

On Windows, use `python run_ascend.py` for the second command. In **Import DICOM**, select `../ascend-practice/dicom`, then choose **Import case**. Inspect the selected CT, RTSTRUCT, RTPLAN, and RTDOSE relationship chain. Use **Select DICOM chain** if the imported set contains alternatives. The generated `tps_dvh.csv` can be selected as the Eclipse reference. The fixture's `benchmark_config.json` records example structure roles, but its prescription fields are unset. This example is for import practice; it does not support a complete validated dosimetry run without an explicit, justified treatment configuration.

## Work through a research case

1. **Import DICOM:** on **Module 1 → Import DICOM**, browse to the case directory and select **Import case**. Confirm the CT, RTSTRUCT, RTPLAN, and RTDOSE counts, patient identity, plan label, Frame of Reference, and selected dose relationship. If several complete chains appear, use **Select DICOM chain** to choose the intended one.
2. **Import DVHs:** in **Eclipse DVH references**, use **Browse Eclipse file** for one `.txt` or `.csv`, or **Browse Eclipse folder** for several text exports. Confirm that the reference is from the selected patient and plan and that D2% and D95% exist for each imported structure. The [DVH import guide](ECLIPSE_DVH_IMPORT.md) gives the export, identity, and troubleshooting checks. A text reference may remain pending until target roles are saved.
3. **Configure treatment:** on **Module 1 → Configure treatment**, enter the documented prescription doses, fractionation, treatment approach, and dose context. Record the source of each prescription and save the configuration. ASCEND does not infer a prescription from RTDOSE maximum.
4. **Map structures:** on **Module 1 → Map structures**, assign GTV and other target roles to the DVH-verified RTSTRUCT ROIs. Confirm each ROI against its contour and intended meaning, then save the mappings. Saving mappings retries a pending Eclipse text import. Structure names and filenames alone do not establish roles.
5. **Validate data:** on **Module 1 → Validation**, select **Validate case**. Resolve blocking findings. Inspect warnings, the Eclipse DVH audit, and import provenance before using downstream results.
6. **Review physical outputs:** inspect dose metrics, spatial PVDR, and individual vertex QA where applicable. Check units, contours, dose-grid geometry, and the selected evidence chain.
7. **Review biological outputs:** use radiobiological and non-local modules only with recorded model parameters and applicability. These outputs are research calculations, not patient-outcome predictions.
8. **Review and export:** retain the selected input identities, configuration, warnings, parameter set, and exact source commit with the case results.

The [Eclipse DVH import guide](ECLIPSE_DVH_IMPORT.md) describes accepted reference exports and identity gates. The [validation status](VALIDATION_STATUS.md) records current evidence and limits of interpretation. The [installed-package smoke test](SMOKE_TEST.md) checks that a distributed build installs and runs; it does not validate clinical use.
