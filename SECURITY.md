# Security and data handling

## Supported version

Security fixes target ASCEND 2.4.2 until a later release supersedes it. Historical versions are retained for provenance and are not supported.

## Report a vulnerability or data exposure

Use [GitHub private vulnerability reporting](https://github.com/kaiwooodger/ASCEND/security/advisories/new). Do not open a public issue containing exploit details, credentials, patient data, private DICOM UIDs, or identifiable clinical material.

Include the ASCEND version, exact commit, affected component, reproduction using synthetic data, and impact. Do not attach clinical files.

## Repository data boundary

ASCEND processes radiotherapy DICOM data. DICOM files, case directories, logs, exports, screenshots, crash reports, and derived arrays may contain protected health information or reconstructable patient data.

- Never commit clinical DICOM, case manifests, validated runs, caches, exports, logs, screenshots, crash reports, dose arrays, masks, meshes, credentials, or machine-specific paths.
- Use only explicitly synthetic, non-clinical fixtures in tests.
- Inspect staged content before every push with `git diff --cached` and `git status --short`.
- Treat removal from the latest commit as insufficient if sensitive data entered Git history. Purge the history and rotate exposed credentials before publication.
- Keep the optional browser workstation bound to localhost unless a separate authenticated deployment and security review has been completed.

## Clinical scope

ASCEND is not approved clinical decision software. Module 3 outputs are research-model results, not toxicity, outcome, TCP/NTCP, or treatment recommendations unless an independently validated result contract explicitly states otherwise.
