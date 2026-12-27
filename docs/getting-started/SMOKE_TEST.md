# Testing and reproducibility

## Installed-package smoke test

This test checks that an ASCEND distribution installs in a new Python environment
outside the source checkout, constructs the Qt workstation, and returns known
BED/EQD2 values. It does not test a DICOM case or establish clinical validity.

## Requirements

- Python 3.11 or 3.12 with `venv` and `pip`, plus permission to create a temporary
  environment and write the report. The checkout's development environment needs
  the `build` package; `pip install -e '.[test,quality]'` provides it.
- Access to package dependencies through PyPI or a configured package cache.
  The test creates a clean environment and installs the built distribution there.
- A Qt-capable graphical runtime. On a headless runner, set
  `QT_QPA_PLATFORM=offscreen`; Linux also needs OpenGL/EGL runtime libraries
  (`libgl1` and `libegl1` on the Ubuntu CI image). A desktop session may use its
  normal Qt platform plugin instead.
- A distribution directory containing **exactly one** wheel for the wheel test,
  or exactly one `.tar.gz` source distribution with `--sdist`. The directory may
  contain one of each when both tests are run.

From the repository root, after activating the development environment:

```bash
python -m build --outdir ../ascend-smoke/dist
python tools/validate_built_wheel.py ../ascend-smoke/dist ../ascend-smoke/wheel.json
python tools/validate_built_wheel.py ../ascend-smoke/dist ../ascend-smoke/sdist.json --sdist
```

For a headless shell, prefix each validation command with
`QT_QPA_PLATFORM=offscreen` on macOS/Linux, or set that environment variable in
the shell before running the commands. The report path may be any writable path
outside the repository.

## Passing result

Both commands must exit with status 0 and write a JSON report. A passing report
contains `smoke.gui_constructed: true`, the installed `ascend_module` path,
`ascend_version`, `bed_gy: [7.5, 60.0]`, and `eqd2_gy: [6.25, 50.0]`.
The analytical values are for single-fraction doses of 5 and 20 Gy with
alpha/beta = 10 Gy. The script checks these values with relative and absolute
tolerances of `1e-12` and requires at least eight GUI pages. The wheel report
uses schema `ASCEND-isolated-wheel-validation-v1`; the source-distribution report
uses `ASCEND-isolated-sdist-validation-v1`.

The script runs the installed package from a temporary working directory.
When `GITHUB_WORKSPACE` is set, it also rejects an `ascend` import resolved under
that checkout. A missing dependency, Qt initialization failure, failed numeric
assertion, or unexpected distribution count causes a non-zero exit and no
passing report. The full test suite and formal synthetic validation remain
separate verification steps in the [reviewer guide](REVIEWER_GUIDE.md).

## Reproduce research outputs

After the package checks pass, [run the synthetic case](EXAMPLE_CASES.md#run-a-synthetic-case).
Compare the physical metrics, spatial graph and biological results with the
worked example. Record the exact source commit and environment alongside the
[formal verification reports](REVIEWER_GUIDE.md#objective-synthetic-checks).

[ASCEND CI](https://github.com/kaiwooodger/ASCEND/actions/workflows/tests.yml)
publishes statement and branch coverage in the `coverage-linux-python311`
artifact. Match the workflow run to the commit under review. Coverage measures
test execution. See [verification and validation](../science/VALIDATION_STATUS.md)
for numerical comparisons and their limits.
