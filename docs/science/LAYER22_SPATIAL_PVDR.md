# Spatial peak-to-valley dose ratio

Layer 2.2 uses the validated GTV and vertex masks on the native RTDOSE grid.
It uses individual vertex structures when available. Otherwise, it splits
the aggregate high-dose mask by 26-connectivity and requires at least two
components.

## Midpoint iPVDR

Each vertex is represented by its centroid in patient coordinates. Connect it
to its nearest neighbours, keeping ties within the configured distance tolerance.
Each undirected edge is counted once.

For vertices `a` and `b`, the edge peak is the average of their D50 values.
The edge valley is the D50 of native dose voxels in a sphere at the midpoint,
inside the GTV and outside all vertex masks. The default radius is 3 mm.

```text
edge peak = (D50(a) + D50(b)) / 2
edge iPVDR = edge peak / midpoint valley D50
plan iPVDR = median of valid edge iPVDR values
```

The valley needs positive dose and enough sampled volume. The analysis
reports the number of valid edges and their interquartile range. Too few
valid edges block the plan endpoint. The structure-based PVDR in Layer 2.1
uses mean doses in the planned high- and low-dose structures.

## Dose gradient

The Paddick gradient index is `V(D >= 0.5 × Rx_H) / V(D >= Rx_H)` over the
selected RTDOSE grid. Each volume sums the physical volumes of voxels meeting
that threshold. The result includes the isodose volume profile. A missing
prescription or empty prescription isodose volume leaves the index unset.
Grid clipping and overlapping low-dose volumes affect interpretation.

## Saddle analysis

For each eligible edge, the saddle analysis searches a corridor around the
line between the two vertices. It finds the path whose minimum dose is
highest. The raw bottleneck is the minimum dose along that path. The saddle
PVDR uses the edge peak divided by the D50 of the valid local sample around
the saddle. Results include the corridor radius, sample support and any
failure reason. The saddle is reported alongside the midpoint result.

See the [kernel reference](SCIENTIFIC_KERNELS.md) for the functions that
implement these calculations.

See the [synthetic case graph](../getting-started/EXAMPLE_CASES.md#module-2-dosimetry-and-spatial-pvdr) in the workstation.
