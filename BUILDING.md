# Building Blunderware 1.0.8

Use a fresh checkout on Windows x64, CPython 3.13.7 x64, and NSIS 3 with
makensis.exe on PATH. Use a short checkout path to avoid Windows path limits.
Run these commands in PowerShell at the repository root. No signing key is needed.

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
python -m pip check
python scripts/engine.py
python -m unittest discover -s tests
ruff check --select E9,F63,F7,F82 --exclude engines .
python build_windows.py
python scripts/release.py v1.0.8
.\scripts\verify.ps1
~~~

If activation is disabled, use .venv\Scripts\python.exe and .venv\Scripts\ruff.exe directly.
The engine step needs network access or --archive pointing to the official sf_19
Windows x86-64 universal ZIP. Its SHA-256 is checked before extraction.
For development, run python chess_analyzer.py after installing the engine.
The application writes local settings, logs and diagnostic crops. Keep them out of commits.

PyInstaller creates the standalone and folder editions from windows/Blunderware.spec.
NSIS packages the folder for the current user. The build runs both engine self-tests.
Use release/ for the two EXEs, portable ZIP and SHA256SUMS.txt.
Run python scripts/sources.py to add Corresponding-Source.zip and refresh checksums.
For offline builds use --cache with the source archives named in that script.
Build from a clean checkout each time. Installer timestamps can change digests.

Test setup, repair and removal in a disposable Windows user profile.
Verify that settings survive repair and unrelated files survive removal.
The portable source folder also supports building the app. Use a full checkout for
tests, release validation and community files.
