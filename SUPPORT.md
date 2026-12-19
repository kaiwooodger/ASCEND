# ASCEND support

ASCEND 2.4.2 is research software maintained through the public GitHub
repository. Support is limited to installation, reproducible software behaviour,
synthetic validation and interpretation of the documented computational states.
It does not include clinical case review, treatment advice or transfer of patient
data.

## Public questions and defects

Use the [GitHub issue tracker](https://github.com/kaiwooodger/ASCEND/issues) for:

- installation and launch problems;
- reproducible defects demonstrated with synthetic data;
- documentation questions;
- feature proposals with a defined research use; and
- non-identifiable validation discrepancies.

Include the ASCEND version, exact Git commit, operating system, Python version,
installation method, observed behaviour and expected behaviour. Use the supplied
bug or validation issue form. Do not include clinical DICOM, patient identifiers,
clinical UIDs, screenshots, logs, case manifests or derived patient-level data.

## Security and data exposure

Report vulnerabilities, credentials and possible protected-data exposure through
[GitHub private vulnerability reporting](https://github.com/kaiwooodger/ASCEND/security/advisories/new).
Follow [SECURITY.md](SECURITY.md). Do not open a public issue containing exploit
details or sensitive material.

## Scientific scope

Questions about a model should identify the documented model, parameter set,
applicability state and relevant provenance. A software response cannot establish
clinical validity or determine whether an output is appropriate for patient care.
The current evidence boundary is maintained in
[docs/science/VALIDATION_STATUS.md](docs/science/VALIDATION_STATUS.md).
