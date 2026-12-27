# Software architecture

![ASCEND modules and dependencies](../figures/ascend-developer-architecture.png)

## Scope

ASCEND 2.4.4 uses module contracts, interface docstrings and comments explaining
non-obvious scientific, identity and persistence constraints. The architectural
audit found documentation gaps; the previous claim that every public interface
was documented was incorrect. Module documentation is present throughout the
unlocked production package, but presence alone does not establish adequacy.
Measured coverage and the remaining symbol inventory are recorded in the
[documentation audit](../refactoring/DOCUMENTATION_AUDIT.md).

The optional browser client also contains boundary comments. It gathers inputs
and presents stored controller results; it does not implement scientific
calculations.

## Tracing a result

For a biological map, start at `ascend/app/viewer.py`. The application requests
any deferred fields from the LQ service. The adapter in
`ascend/visualization/biology/field_adapter.py` checks archive hashes and binds
the stored arrays to the validated geometry. Display smoothing in
`ascend/visualization/biology/mesh.py` acts on mesh vertices only.

The [kernel reference](../science/SCIENTIFIC_KERNELS.md) gives hand calculations
and regression tests. `tests/test_import_direction.py` lists the remaining
compatibility and validation dependencies explicitly. Its test rejects new
dependencies and obsolete exceptions.

## Architectural boundaries

| Area | Responsibility | Explicit exclusion |
|---|---|---|
| `ascend/core` | Stable hashing, provenance, DVH contracts and parameter validation | GUI or service dispatch |
| `ascend/visualization` | Stored field adapters, mesh processing and patient coordinates | Calculation of record |
| `ascend/app` | Case workflow, configuration, invalidation, service dispatch | Scientific calculations |
| `ascend/dicom` | Header discovery, UID chains, ROI identity, strict geometry | Clinical interpretation |
| `ascend/layer1` | Validated-input preparation, provenance, cache, atomic publication | Reimplementation of locked Layer 1 science |
| `ascend/layer2/metrics` | Layer 2.1 handoff, applicability, optional QA evidence | GUI-side metric calculation |
| `ascend/layer2/graph` | Layer 2.2 scope enforcement and stored graph evidence | Interpolation or unsupported-grid claims |
| `ascend/layer3` | Gated fraction history, spatial LQ, MLQ survival/EUD, TR, field storage, and separate Layer 3.2 services | Clinical outcome prediction or GUI-side calculation |
| `ascend/gui` | Native Qt input and physical evidence presentation | Dose, DVH, PVDR, or biological calculation |
| `ascend/web` | Optional localhost controller adapter | Independent scientific logic |
| `ascend/validation` | Independent verification and comparison workstreams | Mutation of validated results |
| `ascend/persistence` | Deterministic, dtype-preserving biological array archives | Scientific calculation or atomic case publication |
| `ascend/visualization` | Stored biological-field adaptation and rendering | Recalculation of authoritative scientific endpoints |

The controller retains its public entry points. Its internal case selection,
configuration, auxiliary-dose registration and downstream dispatch boundaries
are described in the [architecture decisions](../refactoring/ARCHITECTURE_DECISIONS.md).

## Locked scientific source policy

The validated scientific sources in `ascend/scientific/legacy` remain
byte-identical. Comments and docstrings were not inserted into those files
because any edit would invalidate their locked SHA-256 provenance. Their role,
inputs, outputs, and calling boundaries are documented in the unlocked service
modules and existing architecture/validation documents.

The protected sources are:

- `layer1_validated.py`
- `layer21_validated.py`
- `layer22_validated.py`
- `layer22_reference_validated.py`

## Commenting standard

Comments explain contracts, provenance, failure semantics, and non-obvious
scientific or DICOM constraints. They do not narrate individual assignments or
repeat the code. This avoids stale line-by-line commentary while preserving the
information needed to audit and maintain the system.

Critical documented invariants include:

- ROI names are migration/display metadata; RTSTRUCT SOP UID plus ROI number is
  authoritative.
- Imported TPS DVHs containing valid D2% and D95% endpoints are the sole source
  of ROI eligibility for rasterisation and downstream selection.
- DICOM-chain validity and chain selection are independent states.
- RTDOSE frame offsets are never sorted independently from pixel frames.
- Intentionally unselected ROIs do not generate invented metric rows.
- Cache artifacts are hash-verified and materialised without hard links.
- Formal runs and cache entries are atomically published.
- Layer 2.2 unvalidated spacing is outside scope, not invalid DICOM geometry.
- Layer 3.1 implements gated fraction-resolved LQ, MLQ, modelled therapeutic
  ratio and TCP pathways. Computational verification does not establish clinical
  validity of their parameters or predictions.
- Layer 3.2 implements a hypothesis-generating non-local model with explicit
  domain, applicability and interpretation restrictions.
- GUI and browser code present stored results and never calculate science.

## Coverage maintenance

Inspect documentation coverage and enforce the baseline ratchet after adding
unlocked Python modules or interfaces:

```bash
python tools/audit_architecture.py architecture.json
python tools/check_architecture.py
```

The audit requires the `audit` development extra. It reports module, public and
private definition documentation separately. The architecture check rejects new
undocumented definitions and protects frozen-source hashes; it does not certify
existing prose or eliminate recorded debt. Do not use the historical autofill
utility to substitute generic descriptions for scientific contracts.

## Verification

Documentation changes require compilation, boundary checks and frozen-source
integrity verification. Changes to executable examples also require their
associated tests. The normal contribution gates remain in force:

```bash
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
python tools/check_architecture.py
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

The locked scientific hashes must also match the values enforced by the source
integrity regression tests.
