# Eclipse Structure-Volume Diagnostics

This ASCEND 2.4.2 guide documents an analysis-only validation pathway. The
`diagnose-eclipse-volumes` command investigates the preserved PHPROLRT01
`all_vertices` and `all_valleys` formal volume failures.

It reads:

- the formal Eclipse comparison records;
- the referenced stored Layer 1 result;
- the selected RTSTRUCT, RTDOSE and CT series;
- the original Eclipse cumulative-DVH text exports.

It reports contour-stack, CT-voxelised and RTDOSE-sampled volumes separately. The formal comparator remains the stored contour-stack volume. It does not replace that comparator with the representation that agrees best.

The pathway reconstructs the selected masks with the existing locked half-open XOR rasteriser and nearest-neighbour transfer primitives. It checks stored dose masks for bitwise identity and performs two independent CT reconstructions because Layer 1 stores the CT-grid volume but not the CT-grid mask array.

Run:

```bash
cd /path/to/ASCEND_PROJECT
python -m ascend.cli \
  diagnose-eclipse-volumes \
  --case runs/all/ascend_case.json \
  --comparison runs/all/validation/eclipse_dvh/results/eclipse_dvh_comparisons.json \
  --output runs/all/validation/eclipse_dvh/volume_diagnostics
```

The command returns exit code `4` because the original software-agreement failures remain preserved after investigation. Exit code `2` indicates the diagnostic could not be constructed.

No CERR evidence is required or fabricated. No acceptance criterion, formal comparison record, Layer 1 result, or locked scientific source is modified.

## Effective boundary-offset sensitivity

When Eclipse binary masks are unavailable, volume differences may additionally be reported as an equal-component-sphere effective boundary offset. For total source volume `Vs`, Eclipse reference volume `Ve`, and `N` components identified in the ASCEND reconstruction:

```text
r(V, N) = (3 × 1000 × V / (4πN))^(1/3) mm
effective source expansion = r(Vs, N) - r(Ve, N)
```

Positive values mean the source representation is effectively expanded relative to Eclipse. The transform is exact under the declared equal-sphere model. It is not a measured surface displacement, an inferred Eclipse contour-to-voxel rule, or permission to revise a failed formal comparison.

Use `rank_stability_under_uniform_offset` to test comparative volume rankings. It solves every pairwise crossing analytically over the declared offset interval; endpoint sampling alone is not treated as proof.
