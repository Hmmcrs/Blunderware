# Changelog

## 1.0.8

Windows x64 · Stockfish 19

### Features
- Compare up to five suggestions on the board or in a read-only analysis window.
- Choose Silver or Midnight, toggle scores and move classifications, or select a custom UCI engine.

### Distribution changes
- Added build instructions, component license texts and a matching source bundle to the release process.
- Generate SHA-256 values from the packaged Windows files.

### Fixes
- Corrected the portable archive checksum mismatch in the download workflow.

### Known issues
- Obscured squares and unfamiliar pieces can interrupt recognition.
- Recovery without a move history can lose castling rights. Replay from the starting position.

### Requirements
Use 64-bit Windows on an x64 processor. Close the app before installing an update.
All three unsigned editions include the runtime and engine. Verify SHA256SUMS.txt before use.
The tagged source and Corresponding-Source.zip accompany this release.
