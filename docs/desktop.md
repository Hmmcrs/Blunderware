# Blunderware 1.0.8

A Windows screen observer that captures a visible board, tracks recognized positions, analyzes with Stockfish, and draws a click-through topmost overlay. It does not control the browser or make moves. Use only where engine assistance is explicitly permitted.

## Windows x64

Choose one download. Each includes the Python runtime and Stockfish 19.

- **Blunderware-Setup.exe** installs for the current Windows account under `%LOCALAPPDATA%\Programs\Blunderware`. The wizard creates a Start menu shortcut and offers a desktop shortcut. Close Blunderware before updating or uninstalling. To remove it, use Windows Settings → Apps → Installed apps.
- **Blunderware.exe** runs directly. It unpacks its files temporarily on each launch, so startup may take longer.
- **Blunderware-Windows-x64.zip** contains a portable folder. Extract the whole ZIP to a writable location and keep `_internal` and `engines` beside the executable.

To update or repair, quit the running app from its tray menu, run **Blunderware-Setup.exe** again and click **Install**. Setup recognizes an existing copy, replaces the packaged files in place and preserves preferences and the custom engine selection. If Setup reports a locked file, close the app and click **Retry**. There is no need to uninstall first.

Open the installed app from the Start menu or launch **Blunderware.exe** directly for a console-free start. The `run.bat` file is a source development launcher and Windows opens a command window for batch files.

The installed and standalone versions store settings, logs and diagnostics in `%LOCALAPPDATA%\Blunderware`. Uninstalling keeps that folder. The ZIP and source versions keep those files beside the app. These builds are unsigned.

Keep the full practice or review board visible, then press **Start analysis** or **Right Shift**.

### Engine selection

The app uses the included Stockfish 19 Windows x64 universal build automatically. To switch, click **Browse…** under **Engine** and select a trusted UCI engine executable. **Use bundled** restores Stockfish 19. Changing the selection while running restarts analysis. The app remembers your choice. If a custom file is missing at startup, the app uses the included engine and retains the custom path for later.

The original Stockfish package, including its source, build scripts, authors and GPLv3 license, is under `engines/stockfish`. The standalone EXE embeds the same folder. The app uses Stockfish as a separate UCI process.

## Recognition and accuracy

When the promotion menu covers the board, the app holds the last verified position and displays **Waiting for promotion choice**. Choose a piece or cancel. Analysis resumes once the board is clear and the position is verified.

The detector samples the side margins of each square to avoid decorative corners. It adjusts for uneven lighting on textured boards, including brushed metal. Keep the entire board visible while it learns a new set.

Board detection checks the alternating 8x8 square backgrounds and keeps a verified crop steady between frames. It rescans when that grid moves or becomes obscured. It scans visible monitors for a square board and can be stabilized by setting `board_region` in `config.json` as `[left, top, width, height]` in physical screen pixels. Recalibrate clears that rectangle and scans again. Windows display scaling is accounted for by MSS physical coordinates.

**Automatic square tracking** works during bot practice or review. Start analysis with the standard chess starting position visible and wait for recognition before advancing. In a review, rewind to the start first. The app assumes standard piece placement when the first two ranks on each side are filled and the center is empty. Chess960 and custom starting layouts are unsupported.

The app follows the game by checking which squares became empty, became occupied or changed occupants. It compares these changes with legal moves, including castling and en passant, and can follow two moves between observations. This works even when the artwork gives no clue which type of piece moved. No theme selection or browser extension is needed.

Joining midgame, choosing a promotion, missing several moves or seeing ambiguous changes can require a full visual check. The app keeps the opening squares in memory for this fallback. If it cannot verify the pieces, it pauses suggestions. On unfamiliar themes, return to the start of the review and step through the moves.

The detector looks for alternating square backgrounds and identifies highlights by comparing each square with its usual color. Two matching complete observations are required before legal move tracking advances. One skipped update is recovered through legal continuations, preserving castling, en passant, and move counters. Larger gaps can recover from three stable observations and last-move highlights. Recovery clears old recommendations while uncertain.

**Recalibrate** rescans the visible board while retaining the known game history. If last-move highlights are missing or ambiguous, choose **Side to move for recovery** and press **Recalibrate**. This selection is used for recovery only, and is released after a position is accepted. A position rebuilt without history disables castling and displays that limitation. Normal legal tracking preserves known rights. Seeing the starting board resets everything for a new game. En passant can be restored from an unambiguous highlighted double pawn push.

Orientation describes which color is at the bottom. Automatic follows recognized initial and known positions. For an unfamiliar starting layout it expects White's pawns to appear lighter than Black's. Choose White or Black explicitly if necessary. Arrows follow the effective orientation. Starting midgame with an unfamiliar set, Chess960, perspective or 3D boards, heavy textures, and very low contrast may prevent accurate recognition. Testing covers synthetic palettes and artwork, both orientations, highlights, and resizing. Individual Chess.com themes may vary.

## Controls

**Midnight theme** switches the controls and separate analysis board to a dark palette. Uncheck it to return to Silver. The app remembers your choice.

**Move badges** is on by default for bot practice and review. A badge appears at the upper right of the last moved piece in either view. The separate board also spells out the rating next to the turn indicator. The toggle works independently of arrows and scores.

When Stockfish finds a forced mate after a verified move, the badge names the side that can deliver it. **White · Mate in 2** means White can checkmate in two more White moves against best defense. The label also appears when the last move leaves the opponent with a forced mate. It changes to **Checkmate** when the game ends in mate. With scores enabled, each suggestion shows **Mate in N** or **Mated in N** from the perspective of the player about to move.

These are local estimates, independent of Chess.com. The app compares Stockfish evaluations from the mover's perspective. A preliminary grade can change when the search finishes. A small opening list supplies Book. The other grades are Best, Excellent, Good, Inaccuracy, Mistake, Blunder, Great (a standout move), Brilliant (a sound material offer), and Miss (a lost winning chance). Great needs a second engine line to compare. When a previous search was interrupted, the worker may spend up to 0.05 seconds checking that position after publishing current suggestions. Rapid moves can be skipped. Uncertain positions and snapshots without a verified last move have no badge.

Use this feature for bot games or reviewing finished games. [Chess.com's Fair Play Policy](https://www.chess.com/legal/fair-play) prohibits automated analysis during games against other players.

**Separate analysis board** mirrors each verified position in a movable, resizable tool window with no taskbar entry. In this mode the browser overlay is hidden. Up to five moves appear below the board, ranked from left to right with a stripe matching each arrow. Use **Open board** or the tray's **Show analysis board** action to reopen it. The view is read-only and follows board orientation. Recognition uncertainty immediately clears its suggestions and marks any retained position as the last board shown. Stopping analysis also clears recommendations. Leave the actual browser board unobstructed. The separate view's palette prevents it being detected as the source board.

To share the browser without this separate analysis window, share the browser window or place the analysis window on an unshared monitor. A full-monitor share can include the separate window. A missing taskbar entry does not prevent screen capture.

On Windows the controls use a tool window without a taskbar entry. The BLUNDERWARE knight icon in the system tray provides Show controls, Hide controls, Start/Stop analysis, and Quit. Clicking the tray icon restores the controls. Closing the control window exits the app; hiding it through the tray keeps it running. Right Shift still toggles analysis.

- Start/Stop Analysis (press Right Shift from any window, once to start and again to stop); Recalibrate Board
- Browse for a different engine or return to the bundled one
- Depth, thinking time, number of lines, orientation, opacity, arrows, evaluations
- Both views show up to five moves with the rank inside each arrowhead. Stockfish’s top choice has a solid mint-green head marked **1**. The other heads are navy with blue, amber, purple and pink edges. The lines fade near their starting pieces. Arrows sharing a path run side by side. The overlay moves the score list to a quieter corner when needed. Five suggestions require more engine work than one, so the list can fill in gradually.
- Changing suggested moves, depth, thinking time, or CPU threads immediately reanalyzes the current verified position. The Ready status shows returned/available suggestion counts, and logs record requested versus returned lines.
- Logs: `analyzer.log`

The Stockfish worker runs asynchronously, stops searches for superseded positions, and uses the configured thinking-time cap. Analysis runs only when the detected position changes. The overlay is click-through and always on top.

For fast response, use one suggested move and 0.20 seconds thinking time. The app streams early suggestions from depth 4 onward while analysis continues; these can change before the search ends. The status identifies an early suggestion. The thinking-time control supports 0.05 seconds and above, and `poll_ms` in config controls board checks (20 ms by default). Identical verified board images bypass repeated grid and legal-position work; changed square images are classified as needed. Engine work is signaled immediately, and partial suggestions refresh at up to roughly 30 updates per second. Two matching complete board observations are still required, so capture, animations, and recognition add latency beyond engine time. Faster, shallower searches can miss tactics; no setting guarantees an instantaneous or strongest move.

CPU threads controls how many processing threads Stockfish uses (four by default where supported). Changes apply to the next position analyzed. More threads can examine more positions within the same time cap; they do not guarantee a faster first suggestion or a higher reported depth. The engine uses a 128 MiB transposition table, configurable with `hash_mb`. Leave CPU capacity for recognition and the browser. The local short-search comparison on a machine exposing 12 logical CPUs found roughly three times as many searched nodes using four threads, while first-suggestion latency remained about four milliseconds. This is an engine-only measurement, not total screen-to-overlay latency.

## Troubleshooting

- **No board found:** maximize the browser, make the board square and unobstructed, or set `board_region` manually.
- **Uncertain position:** let animations settle with the board unobstructed. If recovery asks for a turn, select Side to move and click Recalibrate Board. Check orientation if joining midgame. Logs record uncertain squares and accepted FENs.
- **Engine error:** click **Use bundled** if you selected a custom engine. If the bundled engine is missing, extract the complete ZIP again. Run `.\Blunderware.exe --check-engine` to check the selected engine without screen capture. See `analyzer.log` for the result.
- Review `analyzer.log` for errors.
- After a persistent recognition failure, `debug/last_failure.png` contains only the cropped board and `debug/last_failure.json` records the interpreted squares, turn highlights, and tracked position. The files are overwritten on the next persistent failure; full desktop screenshots are not saved. Automated synthetic tests do not write these diagnostics.


## Development

See [Building Blunderware](../BUILDING.md).
