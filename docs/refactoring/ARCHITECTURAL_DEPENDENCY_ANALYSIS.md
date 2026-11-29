# Architectural dependency analysis

The comparison uses baseline `da45258` and published implementation `61e63a7`.
The complete static edges are retained in `evidence/baseline-architecture.json`
and `evidence/after-architecture.json`. Arrows below mean dependency or dispatch,
not ownership of scientific results. Diagrams aggregate modules for readability.

## Baseline boundaries

```mermaid
flowchart TD
    GUI[Qt GUI and viewers] --> APP[ApplicationController]
    WEB[Browser adapter and CLI] --> APP
    APP --> DICOM[DICOM ingestion and identity]
    APP --> MODELS[Configuration and treatment models]
    APP --> L1[Layer 1 service]
    APP --> L21[Layer 2.1 metrics]
    APP --> L22[Layer 2.2 graph]
    APP --> L31[Layer 3.1 LQ and response]
    APP --> L32[Layer 3.2 non-local service]
    APP --> REPORT[Reporting and export]
    L1 --> K1[Frozen Layer 1 kernel]
    L21 --> K21[Frozen Layer 2.1 kernel]
    L22 --> K22[Frozen Layer 2.2 kernels]
    L31 --> L1
    L32 --> L31
    L32 -->|private geometry adapter| L22
    GUI -->|private geometry adapter| L22
    BIO[Biological consumers] -->|private NPZ writer| BASIS[LQ basis]
    BV[Biological viewers] -->|private render primitives| PV[Physical viewer]
    ELIG[DVH eligibility] --> IMPORT[Reference import]
    IMPORT --> ECLIPSE[Eclipse text parser]
    ECLIPSE --> ELIG
    VALID[Validation CLI and evidence] --> DICOM
    VALID --> L1
    VALID --> L21
    VALID --> L22
```

## Refactored boundaries

```mermaid
flowchart TD
    GUI[Qt GUI and viewers] --> APP[Stable ApplicationController facade]
    WEB[Browser adapter and CLI] --> APP
    APP --> CASE[Case selection helpers]
    APP --> CONFIG[Configuration reconciliation]
    APP --> AUX[Auxiliary registration]
    APP --> FLOW[Downstream dispatch]
    APP --> REPORT[Reporting and export]
    CASE --> DICOM[DICOM ingestion and identity]
    CONFIG --> MODELS[Configuration and treatment models]
    CONFIG --> ELIG[DVH eligibility]
    AUX --> L1[Layer 1 and auxiliary validation]
    FLOW --> LAYERS[Layer services supplied by facade]
    LAYERS --> L21[Layer 2.1 metrics]
    LAYERS --> L22[Layer 2.2 graph]
    LAYERS --> L31[Layer 3.1 fraction-response stages]
    LAYERS --> L32[Layer 3.2 comparison and spill stages]
    L1 --> K1[Frozen Layer 1 kernel]
    L21 --> K21[Frozen Layer 2.1 kernel]
    L22 --> K22[Frozen Layer 2.2 kernels]
    L31 --> L1
    L32 --> L31
    L22 --> GEOM[DICOM stored geometry contract]
    L32 --> GEOM
    GUI --> GEOM
    BIO[Biological array consumers] --> NPZ[Persistence array writer]
    VIEW[Physical and biological Qt viewers] --> QT[Qt rendering primitives]
    ELIG --> IMPORT[Reference import]
    IMPORT --> ECLIPSE[Eclipse text parser]
    ELIG --> DVH[DVH endpoint contracts]
    ECLIPSE --> DVH
    VALID[Validation CLI and evidence] --> DICOM
    VALID --> L1
    VALID --> L21
    VALID --> L22
    VIS[Biological visualisation adapters] --> STORED[Stored scientific results]
    REPORT --> STORED
```

The dispatch module receives a callable; it does not construct the controller or
Qt objects. The facade continues to construct and expose the established
services. No dependency-injection framework or duplicate result model was added.

## Measured coupling

| Measurement | Baseline | Refactored |
|---|---:|---:|
| Detected multi-module import cycles | 1 | 0 |
| Private imports across all audited scopes | 21 | 12 |
| Private imports within production | 14 | 3 |
| Controller distinct internal import targets | 23 | 27 |
| Layer 3.1 service distinct internal import targets | 24 | 25 |
| Exact AST duplicate candidates | 0 | 0 |

The reduction concerns inappropriate private dependencies, not every measure of
coupling. The controller now imports its extracted collaborators and retains
existing service constructors; its static fan-out increased. Extraction moves
responsibilities to named boundaries but does not remove their inherent logic.

Three production private imports remain: the Layer 3.1 viewer's CAD scene builder
and mesh worker, and `response.incremental_lrt`'s fraction-delivery helper in
`response.course`. They are within their existing subsystems. Their promotion to
public APIs requires a contract decision; renaming alone would not improve
cohesion. Test imports retained for compatibility and implementation verification
are listed separately in the evidence.

## Enforcement and limitations

`tools/check_architecture.py` checks protected hashes, new documentation gaps,
the four prohibited private-interface families, new presentation-to-scientific
implementation edges and new static cycles. Tests exercise rejection of those
violations. Existing presentation imports are baselined rather than silently
declared absent.

The graph includes type-only and deferred imports. It does not resolve dynamic
imports, Qt signal targets, reflection or private attributes reached through
objects. Consequently, it cannot prove that a presenter contains no scientific
arithmetic. Existing viewer adaptation and result presentation require semantic
review alongside architecture tests. A zero exact-AST duplicate count does not
exclude near-duplicate or scientifically distinct expressions.

Reproduce with `python tools/audit_architecture.py architecture.json` and
`python tools/check_architecture.py`. The audit inspects tracked Python files;
stage a new source file before measuring it.
