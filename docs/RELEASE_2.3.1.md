# ASCEND 2.3.1

Release identifier: `ASCEND-2.3.1-ATTESTED-AUXILIARY-PATIENT-IDENTITY-20261007`

Release date: 2026-10-07 Australia/Sydney

## Objective

ASCEND 2.3.1 permits a managed auxiliary cERT chain whose PatientID differs
from the validated primary LRT case when the importing user explicitly attests
that both chains belong to the same patient.

## Identity decision

The override is available only when the auxiliary RTDOSE and RTPLAN have the
same non-empty PatientID. ASCEND continues to block disagreement between those
two source objects. It also continues to require direct RTDOSE-to-RTPLAN
linkage, exact Frame of Reference and native-grid compatibility, physical dose,
finite non-negative values, and resolved fraction representation.

The workstation presents a confirmation before applying the override. The
immutable component artifact records both PatientIDs, the attestation text, the
override state, a warning, and provisional interpretation status. The warning
is propagated into fraction-history and Module 3 evidence; it is not converted
into a silent pass.

## Scientific scope

The change affects DICOM identity acceptance and provenance only. It does not
change dose values, fraction reconstruction, P/Q accumulation, LQ/MLQ equations,
TCP equations, spatial sampling, or geometry requirements. Independent patient
identity verification remains mandatory before interpreting results.
