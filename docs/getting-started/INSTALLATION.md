# Installation

## Windows x64 installer

The Windows x64 installer bundles Python and installs ASCEND for the current user. Use the same procedure on each workstation where you need ASCEND.

1. On the destination workstation, download the [ASCEND 2.4.4 Windows x64 installer](https://github.com/kaiwooodger/ASCEND/releases/download/v2.4.4-retrospective/ASCEND-2.4.4-Windows-x64-Setup.exe). You can also download the installer on another computer and transfer it using your organisation's approved method.
2. Verify the downloaded file against `SHA256SUMS.txt` from the [same GitHub release](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective). Use the PowerShell command below.
3. Run the installer, complete Setup, then open **ASCEND** from the Windows Start menu. Administrator privileges are normally unnecessary. The installer is unsigned, so Windows SmartScreen may flag it.

In PowerShell, from the folder containing the installer, run:

```powershell
Get-FileHash .\ASCEND-2.4.4-Windows-x64-Setup.exe -Algorithm SHA256
```

Compare the displayed hash with the entry for the `.exe` in `SHA256SUMS.txt`.

## Python wheel

Use Python 3.11 or 3.12 on Windows, macOS or Linux with a graphical desktop.
Download the wheel and `SHA256SUMS.txt` from the [same release](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective).
In the download directory run `shasum -a 256 *.whl` on macOS, `sha256sum *.whl`
on Linux or `Get-FileHash *.whl -Algorithm SHA256` in PowerShell.
Stop if the digest differs from the entry for that wheel.

Create an environment with `python -m venv .venv`. Activate it with
`source .venv/bin/activate` on macOS or Linux, or `.venv\Scripts\activate.bat`
in Windows Command Prompt. Install and launch the application.

```bash
python -m pip install ./ascend_lrt-2.4.4-py3-none-any.whl
python -m pip check
ascend gui
```

## First run

[Open the PHPROLRT01 phantom](EXAMPLE_CASES.md#phprolrt01-phantom-demo) and verify
the imported plan and dose. For source installation and headless test requirements,
see the [independent reviewer guide](REVIEWER_GUIDE.md#installation-and-first-execution).
