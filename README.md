# Block Blast Helper v0.8.0

Android helper for Block Blast with automatic board scans, shape-by-shape move guidance, and optional one-piece-at-a-time AUTO.

## v0.8.0 recognition and speed changes

- Replaces fixed 3×3 tray sample points with connected-component detection of individual tile faces. It groups components into the three trays, reconstructs each shape on a 3×3 lattice, and uses the exact detected center of the first occupied tile as the drag start.
- Counts and reports actual tile cells per piece (for example, piece 1: 2 cells; piece 2: 1 cell; piece 3: 3 cells).
- Uses luminance for board occupancy instead of a green-only test, supporting both green and gold tile themes.
- Captures at most one analysis frame every 350 ms and checks for a new frame after hiding the rainbow overlay, preventing stale frames containing the previous guide from being read.
- Runs foreground polling and board analysis more frequently without creating a bitmap for every display frame.

## First-time setup

1. Install and open the helper.
2. Choose the installed Block Blast app.
3. Start screen capture and grant Android's screen-capture permission.
4. Enable the helper's Accessibility service.
5. Grant display-over-other-apps permission.
6. Open Block Blast. The helper reads the board and all three tray slots automatically.
7. Confirm the displayed cell counts and rainbow outlines before enabling AUTO.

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
cd BlockBlastHelper
gradle assembleDebug
```

## Limitations

The connected-component detector is calibrated for the supplied 8×8 board and the visible 3×3 piece tray. It has been checked against supplied green- and gold-tile screenshots; other game skins, board scales, or tray layouts may require calibration. GitHub Actions confirms compilation and packaging, but cannot verify touch coordinates on the user's device. Check the counted cells and rainbow outlines before enabling AUTO.

Screenshots are processed locally on device and are not uploaded to an external server.
