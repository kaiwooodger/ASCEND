# ASCEND 2.3.2

Release identifier: `ASCEND-2.3.2-VARIAN-DUAL-LAYER-RTPLAN-20261007`

Release date: 2026-10-07 Australia/Sydney

ASCEND 2.3.2 adds managed auxiliary-component support for Varian private RT
Plan Storage `1.2.246.352.70.1.70`. Acceptance requires an exact RTDOSE
class-and-instance reference, Varian manufacturer provenance, photon beams,
both `MLCX1` and `MLCX2`, no ion-beam sequence, and fraction-group evidence.

Private-class use is stored as a warning with provisional interpretation. The
patch does not change physical dose values, fraction reconstruction, geometry
requirements, or radiobiological equations.

This release was produced as a user-directed expedited compatibility patch
without running the repository test suite or CI verification pipeline.
