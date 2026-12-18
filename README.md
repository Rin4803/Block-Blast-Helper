# Block Blast Helper v0.5.0

Android helper for Block Blast. The app scans the live board and all visible tray slots, then draws numbered placement shapes directly over the board.

## v0.5.0 fixes

- Corrected the third tray's horizontal anchor. The previous value shifted the L-piece scan left and missed its upper tile, reading the L as a three-tile line.
- Corrected AUTO's pickup coordinate. Tray scan points were already tile centers, but AUTO added another half-tile offset, starting the gesture between blocks.
- Recalibrated the 8×8 board's inner tile-grid bounds against the supplied 691×1536 capture.
- Aligns the rainbow hint layer with the MediaProjection screen origin when the floating window is inset below the status bar.
- Hides the helper's own hint layer briefly while taking each scan frame, so glowing edges and number markers do not affect board recognition.
- Gives each planned block a distinct moving rainbow phase and a small sequence number (1, 2, 3), making adjacent pieces easier to tell apart.
- AUTO continues one move at a time and rescans the board before proceeding; it stops if the board/tray state does not change.

## First-time setup

1. Install and open the helper.
2. Choose the installed Block Blast app.
3. Start screen capture and grant Android's screen-capture permission.
4. Enable the helper's Accessibility service.
5. Grant display-over-other-apps permission.
6. Open Block Blast. The helper reads the board and draws numbered placement outlines.
7. Check that the outlines match the empty cells before turning on AUTO.

The overlay controls are menu collapse, AUTO on/off, and hints on/off.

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
cd BlockBlastHelper
gradle assembleDebug
```

## Limitations

The workflow verifies that the Android project compiles and packages. It cannot emulate actual touch input on the user's phone. The reader calibration is based on the supplied 691×1536 Block Blast layout; substantially different aspect ratios or game UI layouts may need a separate calibration. Check that numbered rainbow outlines sit inside the intended cells before enabling AUTO. AUTO stops if a move does not appear to register.

Screenshots are processed locally on device and are not uploaded to an external server.
