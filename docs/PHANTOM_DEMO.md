# PHPROLRT01 phantom demo

This example lets a new user practise the ASCEND import workflow with a non-patient phantom export. It contains 164 CT images, one RTSTRUCT (contours), one RTPLAN (treatment plan), one RTDOSE (dose grid), and an Eclipse cumulative-DVH (dose-volume histogram) text export. The bundle is stored in the [ASCEND repository data branch](https://github.com/kaiwooodger/ASCEND/tree/data/phprolrt01-phantom-v1/phantom-demo). The download script verifies each archive part and the assembled ZIP by SHA-256 before extraction.

The source export's identifying metadata, staff and institution fields, private DICOM tags, dates, and UIDs were replaced for public distribution. CT and RTDOSE pixel bytes were preserved. This is research demonstration data, not a clinical case or an external validation standard.

## 1. Install ASCEND

Use Python 3.11 or 3.12. From the repository root on macOS or Linux:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

On Windows, activate the environment with `.venv\Scripts\activate`. The [medical physicist guide](MEDICAL_PHYSICIST_GUIDE.md) gives the general installation and research-case workflow.

## 2. Download the phantom case

Run this command from the repository root while connected to the internet:

```bash
python tools/download_phantom_demo.py
```

The script creates `../ascend-phantom-demo`, beside the repository. Allow approximately 300 MB of free disk space for the 47 MB archive and extracted DICOM files. The verified archive SHA-256 is `d02f052d4ac856db0e41ca739f4e5bfc64e1d0320bda8f6cbc9116d4a2df4eb6`.

## 3. Open and inspect the case

Launch ASCEND from the repository root:

```bash
./run_ascend.py
```

On Windows, use `python run_ascend.py`.

1. Open **Import DICOM**. Select `../ascend-phantom-demo/DICOM` with **Browse**. Enter `PHPROLRT01-demo` as the **Case storage name**, then select **Import case**.
2. Confirm that ASCEND reports 164 CT images, one RTSTRUCT, one RTPLAN, and one RTDOSE. One complete RTDOSE → RTPLAN → RTSTRUCT → CT chain should be selected. The plan label is `Lattice_LLU2`.
3. Under **Eclipse DVH references**, select `../ascend-phantom-demo/eclipse_dvh.txt` with **Browse Eclipse file**. The export contains nine structures and D2% and D95% endpoints. Check the displayed patient ID `PHPROLRT01` and plan label against the selected DICOM chain.
4. Inspect the imported structure names and chain details. ASCEND stores the imported case automatically; use **Open ASCEND case** to return to it later.

## What this demo establishes

The exercise checks installation, GUI launch, DICOM discovery, relationship selection, and TPS DVH import on one phantom case. The RTPLAN is marked **unapproved**. The RTSTRUCT has no GTV ROI, and the export does not independently establish both ASCEND prescription values `Rx_L` and `Rx_H`. Do not relabel CTV as GTV or invent prescriptions to force a complete Layer 1 or downstream run. Use the [synthetic smoke test](SMOKE_TEST.md) for automated installation checks and a characterised research case for a full scientific workflow. Current evidence and interpretation limits are recorded in [validation status](VALIDATION_STATUS.md).
