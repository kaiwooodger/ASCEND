# Using ASCEND as a medical physicist

ASCEND 2.4.2 is a desktop research workstation for DICOM-RT validation, lattice radiotherapy dosimetry, and model-dependent radiobiology. It imports treatment-planning evidence; it does not create or approve a treatment plan. Use an approved environment for patient data and keep case files outside the source checkout.

## Install and launch

Use Python 3.11 or 3.12 on Windows, macOS, or Linux. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
./run_ascend.py
```

On Windows, activate with `.venv\Scripts\activate` and launch with `python run_ascend.py`. In later sessions, activate the same environment and run the launcher again. A graphical desktop session is required.

## Practice with synthetic data

For a downloadable phantom DICOM-RT export and a guided first run, use the [PHPROLRT01 phantom demo](PHANTOM_DEMO.md). The smaller generated example below is useful for import practice without a download.

Generate a non-clinical DICOM-RT example outside the checkout:

```bash
python benchmarks/generate_eclipse_fixture.py ../ascend-practice/dicom --profile small
./run_ascend.py
```

On Windows, use `python run_ascend.py` for the second command. In **Import DICOM**, select `../ascend-practice/dicom`, then choose **Import case**. Inspect the selected CT, RTSTRUCT, RTPLAN, and RTDOSE relationship chain. Use **Select DICOM chain** if the imported set contains alternatives. The generated `tps_dvh.csv` can be selected as the Eclipse reference. The fixture's `benchmark_config.json` records example structure roles, but its prescription fields are unset. This example is for import practice; it does not support a complete validated dosimetry run without an explicit, justified treatment configuration.

## Work through a research case

1. **Import DICOM:** select a complete CT, RTSTRUCT, RTPLAN, and RTDOSE export. Confirm patient, plan, and Frame of Reference identities and the selected dose relationship.
2. **Configure treatment:** enter the documented prescription doses, fractionation, and dose context. Select the planning-system DVH export or folder. ASCEND requires D2% and D95% for each imported structure; it does not infer a prescription from RTDOSE maximum. Save the configuration.
3. **Map structures:** assign GTV and other target roles to verified RTSTRUCT ROIs using the DVH bindings. Save the mappings. Structure names and filenames alone do not establish their roles.
4. **Validate data:** run **Validate case**. Resolve blockers and inspect warnings before using downstream results.
5. **Review physical outputs:** inspect dose metrics, spatial PVDR, and individual vertex QA where applicable. Check units, contours, dose-grid geometry, and the selected evidence chain.
6. **Review biological outputs:** use radiobiological and non-local modules only with recorded model parameters and applicability. These outputs are research calculations, not patient-outcome predictions.
7. **Review and export:** retain the selected input identities, configuration, warnings, parameter set, and exact source commit with the case results.

The [Eclipse DVH import guide](ECLIPSE_DVH_IMPORT.md) describes accepted reference exports and identity gates. The [validation status](VALIDATION_STATUS.md) records current evidence and limits of interpretation. The [installed-package smoke test](SMOKE_TEST.md) checks that a distributed build installs and runs; it does not validate clinical use.
