# Lattice radiotherapy plan evaluation

Use the [complete synthetic case](../getting-started/EXAMPLE_CASES.md#run-a-synthetic-case)
to practise this workflow. The public import phantom lacks the target and
prescription information needed for this analysis.

## Verify the inputs

Follow the [case checklist](../getting-started/MEDICAL_PHYSICIST_GUIDE.md#work-through-a-research-case).
Confirm the selected dose grid, plan, contours, reference histogram and
prescriptions. Save the structure roles, select **Validate case** and resolve
blocking findings. Retain the warnings with the results.

## Compare the two dose ratios

In **Physical dose metrics**, select **Run complete dosimetry analysis**.
Inspect target coverage, the high-dose volume outside the gross tumour volume
and the sampled volumes behind each mean. In **Individual vertex QA**, open
**Hover graph overview** and inspect each connection.

| Quantity in the synthetic case | Dose samples | Expected ratio |
| --- | --- | --- |
| [Structure-based peak-to-valley dose ratio](../science/LAYER21_SUPPORTING_OUTPUTS.md) | Mean peak dose 20 Gy and mean dose in the planned valley structure 5 Gy | 4 |
| [Spatial ratio](../science/LAYER22_SPATIAL_PVDR.md) | Peak 20 Gy and midpoint valley 10 Gy on each of four edges | Median 2 |

The structure and midpoint sample different regions. Report the sampling
method with each ratio. These values apply only to this fixture.

## Record the result

Save the selected input identities, configuration hash, dose units, warnings,
interpretation status and exact source commit. Check the
[limits of the evidence](../science/VALIDATION_STATUS.md) before comparing plans.
For a second treatment component, follow the
[combined dose workflow](AUXILIARY_CERT_SOURCE_QA.md).
