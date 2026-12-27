# ASCEND 2.4.4 release

The [immutable release](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective)
points to commit `e526ee2f3479d26925e84c9ba7ebf45c7b6b4804`. Its assets and release
notes describe that snapshot. Subsequent source refactoring belongs to the
development branch until a new release is tagged.

See the [reviewer guide](../getting-started/REVIEWER_GUIDE.md) and [validation status](../science/VALIDATION_STATUS.md).

## Installation and compatibility

The Windows x64 installer bundles Python. The wheel requires Python 3.11 or
3.12 on Windows, macOS or Linux. The workstation needs a graphical desktop.
[Verify the download and install ASCEND](../getting-started/INSTALLATION.md)
before [checking the phantom import](../getting-started/EXAMPLE_CASES.md#phprolrt01-phantom-demo).

## Known limitations

The installer is unsigned. The phantom supports import checks only.
Combined treatment evaluation assumes aligned coordinates and performs no
image registration. Review [dose resampling restrictions](../workflows/AUXILIARY_DOSE_RESAMPLING.md)
before combining components. Research calculations have no established
clinical decision-making or patient-outcome validity.

See the [2.4.4 changelog](https://github.com/kaiwooodger/ASCEND/blob/main/CHANGELOG.md#244)
for the cumulative record.
