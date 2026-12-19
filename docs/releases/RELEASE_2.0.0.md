# ASCEND 2.0.0

Release identifier: `ASCEND-2.0.0-PRODUCTION-WORKFLOW-20261002`

## Production interface

ASCEND now presents one explicit three-module workflow:

1. Module 1 — Validation
2. Module 2 — Dosimetry
3. Module 3 — Radiobiology

The Qt workstation and localhost browser adapter use purpose-based labels in navigation, actions, status summaries, prerequisites, empty states, viewer guidance, and export dialogs. Internal Python package paths, persisted result keys, API routes, and scientific identifiers remain unchanged for compatibility and reproducibility.

## Theme

The desktop application applies the Qt 6 Fusion style with a deterministic dark palette. This removes operating-system-dependent light/dark variation and gives controls, tables, navigation, cards, status pills, and viewers one consistent production appearance.

## Scientific impact

This release changes presentation, workflow guidance, packaging identity, and documentation. It does not change validated dose, geometry, PVDR, BED, EQD2, MLQ, EUD, TCP, or non-local model calculations.

## Installation and launch

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
ascend gui
```

## Release verification

The tagged-release workflow accepts only `v2.0.0-retrospective`. It reruns the complete tests, repository-boundary audit, static checks, and synthetic formal validation; builds wheel and source distributions; verifies the wheel in isolation; creates SHA-256 checksums; and publishes an immutable GitHub release.
