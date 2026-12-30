<p align="center"><img src="assets/ui/tray.svg" alt="" width="90"></p>
<h1 align="center">Blunderware</h1>
<p align="center"><em>Become the player you pretend to be in 3 clicks.</em></p>

<p align="center">
<a href="https://github.com/Hmmcrs/Blunderware/actions/workflows/windows.yml"><img src="https://github.com/Hmmcrs/Blunderware/actions/workflows/windows.yml/badge.svg" alt="Windows build and tests"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--only-blue" alt="GPL-3.0-only"></a>
<a href="https://github.com/Hmmcrs/Blunderware/releases"><img src="https://img.shields.io/github/v/release/Hmmcrs/Blunderware" alt="Latest release"></a>
</p>

<p align="center"><a href="docs/desktop.md">Documentation</a> · <a href="https://github.com/Hmmcrs/Blunderware/releases/latest">Download</a> · <a href="CHANGELOG.md">Changelog</a></p>

Blunderware recognizes a chessboard on your Windows screen and analyzes it locally
with Stockfish 19. It suggests moves and leaves the pieces to you.

<p align="center"><img src="docs/controls.png" width="48%" alt="Control panel in Midnight"><img src="docs/board.png" width="43%" alt="Separate analysis board with ranked suggestions"></p>

## Review a position

- Compare one to five variations, evaluations and move classifications.
- Display click-through arrows or open the read-only analysis board.
- Choose Silver or Midnight, set time, depth and threads, or select a trusted UCI engine.

## Install on Windows x64

Download the unsigned [release](https://github.com/Hmmcrs/Blunderware/releases).
Compare Get-FileHash output with SHA256SUMS.txt. Run Blunderware-Setup.exe for a per-user
installation, run Blunderware.exe directly, or extract the entire portable ZIP to a writable folder.
All editions bundle Stockfish. Put the full board on screen and press Right Shift to start or stop.

**Fair play.** Use analysis only where permitted. Chess.com and Lichess prohibit
outside engine help in games against other players.

## Build and inspect

Use Python 3.13.7 x64 and NSIS 3 on Windows. In a clean virtual environment run

~~~powershell
python -m pip install -r requirements.lock
python scripts/engine.py
python -m unittest discover -s tests
python build_windows.py
~~~

[Build and release instructions](BUILDING.md) cover checksums, offline inputs and the installer.

| Area | Entry points |
| --- | --- |
| Capture and engine | chess_analyzer.py coordinates MSS, OpenCV, chess and the UCI process. |
| Tracking | tracking.py, square_tracking.py and visual_theme.py reconcile observations with legal moves. |
| Interface | client_ui.py, mirror_board.py, hotkey.py and move_arrows.py use PySide6. |
| Classification | move_ratings.py evaluates the previous move. |
| Packaging | windows/ holds NSIS and PyInstaller inputs. scripts/ verifies the release files. |

## Settings and privacy

Defaults live in chess_analyzer.py under DEFAULTS. New configurations use Silver,
depth 16, three suggestions and 2.5 seconds. Installed and standalone editions use
%LOCALAPPDATA%\Blunderware. Portable and source editions write beside the app.
Analysis works offline. A selected custom engine runs as a local program and can have
its own network behavior. Review analyzer.log and debug/ before sharing any diagnostics.

Obscured squares and unfamiliar pieces can interrupt recognition. Replaying from
the starting position restores history needed for castling. Ratings are estimates.
See the [desktop guide](docs/desktop.md).

## Project

Developed by [@Hmmcrs](https://github.com/Hmmcrs). See [Contributing](CONTRIBUTING.md)
and [Security](SECURITY.md). Original code is licensed under [GPL-3.0-only](LICENSE).
Thanks to the Stockfish developers and the Python, Qt, chess, NumPy, OpenCV and MSS
communities. See [third-party notices and corresponding source](THIRD_PARTY_NOTICES.md).
