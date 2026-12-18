# Block Blast Helper v1.1.0

Android helper for Block Blast with automatic board scans, shape-by-shape move guidance, labelled tray pieces, and optional one-piece-at-a-time AUTO.

## v1.1.0 recognition fixes

- Lowers the board occupancy threshold from 115 to 65 luma. The supplied screenshots show empty cells near luma 37 and dark red/blue occupied cells around 90–100, so the old threshold treated occupied cells as empty and drew guides over existing blocks.
- Replaces connected-component tray detection with a centred 5×5 tile-centre lattice. Adjacent faces no longer merge into a single blob, and 4/5-tile bars or tall pieces are no longer rejected by a 3×3 coordinate limit.
- Tests both half-cell phases on each tray axis to support even-width and even-height shapes.
- Detects the three tray slots independently and places a 1/2/3 badge at each detected piece's true top-left occupied tile.
- AUTO now releases at the exact target-cell centre. It no longer stops at 98.5% of the path, which could leave the piece short of the snap point.
- Slows the rainbow sweep and reduces overlay redraw frequency.

## v1.0.0 stability changes

- Keeps the rainbow overlay visible during scans to prevent blinking.
- Avoids resetting the guide when the board and tray shapes have not changed.
- Displays a number beside each detected tray piece.
- Shows only the first actionable move, then re-scans after the piece is placed.

## First-time setup

1. Install and open the helper.
2. Choose the installed Block Blast app.
3. Start screen capture and grant Android's screen-capture permission.
4. Enable the helper's Accessibility service.
5. Grant display-over-other-apps permission.
6. Open Block Blast. The helper reads the board and three tray pieces automatically.
7. Confirm the board outline and the 1/2/3 tray labels before enabling AUTO.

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
python3 scripts/apply-v100-stable-guides.py
python3 scripts/apply-v110-grid-recognition.py
cd BlockBlastHelper
gradle assembleDebug
```

## Limitations

The grid detector is calibrated against the supplied 691×1536 game layout. Different screen ratios, game versions, or tray layouts may need further calibration. GitHub Actions confirms compilation and packaging; it cannot verify gestures on the user's phone. Confirm that all three piece numbers and the highlighted empty cells match the game before enabling AUTO.

Screenshots are processed locally on device and are not uploaded to an external server.
