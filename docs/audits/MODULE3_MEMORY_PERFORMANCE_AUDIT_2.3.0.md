# Module 3 memory and performance audit — ASCEND 2.3.0

## Scope

The audit covers the primary LRT plus managed auxiliary cERT path through
fraction-history reconstruction, P/Q construction, mask loading, MLQ survival,
spatial LQ output, and Poisson TCP. It targets avoidable allocations and repeated
whole-volume work. It does not alter scientific equations or reduce numerical
input resolution.

## Pre-correction pressure points

For `N` dose voxels, one float32 field consumes `4N` bytes, one float64 field
consumes `8N` bytes, and one Boolean mask normally consumes `N` bytes. A
512 x 512 x 200 grid contains 52,428,800 voxels: approximately 200 MiB per
float32 field, 400 MiB per float64 field, and 50 MiB per mask.

The previous path could simultaneously retain two component event fields, P and
Q, every Layer 1 mask, MLQ effect and survival, a maximum-fraction field, and
temporary byte or encoded-array copies. TCP full-map execution added six more
whole-grid fields plus float64 intermediates. This could exceed several GiB on a
typical clinical grid before viewer or operating-system overhead.

The following avoidable work was identified:

- repeated dose-array hashing and statistics while serialising event evidence;
- repeated calculation of the history hash and maximum-fraction field;
- decoding every rasterised mask even when only tumour and selected OAR masks
  were configured;
- unconditional maximum-fraction allocation;
- retaining MLQ effect after survival had been derived;
- unconditional TCP diagnostic-field allocation, including every sensitivity
  iteration;
- full `.tobytes()` copies during P/Q hashing and full `read_bytes()` copies while
  writing deterministic NPZ caches.

## Corrections

ASCEND 2.3.0 caches immutable event evidence and history-derived fields, loads a
configuration-specific mask subset, makes maximum-fraction allocation
conditional, releases tumour effect after conversion, and performs scalar-only
TCP unless full maps are requested. Hashing is chunked and NPZ cache members are
streamed.

The main non-materialised LRT+cERT path now avoids the maximum-fraction field,
unused masks, retained effect, and all six TCP output grids. This removes the
largest avoidable peak allocations while preserving event, P/Q, survival, and
selected-mask data required by the calculation.

## Remaining bounded limitations

- Compressed NPZ dose inputs must still be decompressed into a NumPy array.
- Each biologically distinct stored fraction field consumes one grid-sized
  float32 array. Repeated identical fractions share one field and multiplicity;
  genuinely different fraction fields cannot be collapsed without changing the
  quadratic term.
- Tumour survival remains a grid-sized float64 field while downstream response
  and TCP branches consume it.
- Enabling full spatial-field materialisation intentionally creates requested
  grid-sized outputs and requires corresponding memory and disk capacity.
- Viewer rendering and mesh extraction have separate memory costs outside this
  calculation-path audit.

Use a 64-bit Python runtime. Leave full-map materialisation disabled for scalar
and ROI endpoint analysis. Enable it only when voxel-field export or viewing is
required.
