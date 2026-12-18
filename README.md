# Block Blast Helper v0.9.0

Android helper for Block Blast. It scans the live board and visible tray pieces, then draws the currently actionable placement over the board.

## v0.9.0 guide correctness

- Shows only the first move that can be applied to the board as it exists now. Later simulated moves are not drawn together because completing rows or columns changes the board and invalidates those later coordinates.
- After a placement, the helper scans the changed board again and then presents the next move.
- The guide badge now identifies the actual tray piece number (left, middle, right), rather than the move order.
- The status panel lists each detected piece's bounding dimensions and exact cell count, then lists the exact row/column cells for the active placement.
- Positions the guide using the overlay View's measured on-screen origin to account for Android status-bar insets.
- Clips rainbow outlines to the board frame so no guidance is drawn outside the 8×8 grid.

## v0.8.0 recognition and speed changes

- Detects individual bright square tile faces by connected components and reconstructs each 3×3 tray shape.
- Uses the exact detected center of the first occupied tray tile as the AUTO drag origin.
- Reports the actual number of tile cells in each piece.
- Uses luminance for board occupancy and scans fresh frames after temporarily hiding the hint layer.
- Limits frame conversion and scan polling to reduce latency without creating bitmaps for every display frame.

## First-time setup

1. Install and open the helper.
2. Choose the installed Block Blast app.
3. Start screen capture and grant Android's screen-capture permission.
4. Enable the helper's Accessibility service.
5. Grant display-over-other-apps permission.
6. Open Block Blast. The helper reads the board and tray pieces automatically.
7. Check the single numbered outline and row/column locations before enabling AUTO.

The overlay controls are menu collapse, AUTO on/off, and hints on/off. AUTO places one piece, waits for the game to settle, then scans again before the next move.

## Build APK

GitHub Actions builds `assembleDebug` on pushes to `main`, pull requests, or manual workflow dispatch. Open the latest successful **Android Debug APK** run and download the `BlockBlastHelper-debug-apk` artifact.

## Build locally

Requirements: JDK 17, Android SDK Platform 35, Build Tools 35.0.0, Gradle 8.7.

```bash
tar -xJf BlockBlastHelper-Source.tar.xz
python3 scripts/apply-v030-fixes.py
python3 -c "import base64,zlib; exec(zlib.decompress(base64.b64decode(open('scripts/apply-v040.py.z','rb').read())))"
python3 scripts/apply-v040b.py
python3 scripts/apply-v050-fixes.py
python3 scripts/apply-v060-fixes.py
python3 scripts/apply-v070-crash-resilience.py
python3 scripts/apply-v080-recognition-speed.py
python3 scripts/apply-v090-actionable-guides.py
cd BlockBlastHelper
gradle assembleDebug
```

## Limitations

The tray detector is calibrated for the supplied 8×8 board and 3-piece tray layout. Other skins, screen ratios, and game UI layouts may need calibration. GitHub Actions confirms compilation and packaging but cannot verify actual touch gestures on the user's phone. Confirm the active piece number and exact target cells before enabling AUTO.

Screenshots are processed locally on device and are not uploaded to an external server.
