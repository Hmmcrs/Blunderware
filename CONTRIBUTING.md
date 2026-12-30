# Contributing to Blunderware

For a recognition issue, try a completed game from its starting position first.
Include the board orientation, display scale and a short legal move sequence.
For engine issues include the UCI engine name, depth, time, threads and suggestion count.
Use [private reporting](SECURITY.md) for security problems.

1. Fork the project and create a branch from main.
2. Follow [BUILDING.md](BUILDING.md) to create a clean Windows environment.
3. Keep changes focused. Add a unittest in tests/ for a rule, tracker or interface regression.
   Prefer synthetic boards. Only include images you can redistribute with their provenance.
4. Run the tests and Ruff checks in the build guide. For UI changes check both palettes,
   the overlay and separate board.
5. Open a pull request describing the observable change, test results and limitations.
   Check the staged diff for settings, debug captures, identifying paths and private commit metadata.

By submitting original work you agree it can be distributed under GPL-3.0-only.
Identify third-party code and artwork, license terms and source URLs separately.
