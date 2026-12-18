# Block Blast Helper v0.6.0

Android helper for Block Blast. It scans the live board and visible tray slots, then draws numbered placement outlines over the board.

## v0.6.0 fixes

- Removed a duplicate screen-coordinate translation from the full-screen rainbow overlay. The overlay now draws in its own full-screen coordinate space, avoiding a second offset that could place all hints outside the visible area.
- Added live scan diagnostics to the floating panel: detected occupied board cells out of 64 and detected tray pieces out of 3.
- Retains automatic board scanning, rainbow outlines, numbered move order, and one-piece-at-a-time AUTO validation.

## First-time setup

1. Install and open the helper.
2. Choose the installed Block Blast app.
3. Start screen capture and grant Android's screen-capture permission.
4. Enable the helper's Accessibility service.
5. Grant display-over-other-apps permission.
6. Open Block Blast. The helper reads the board and draws numbered placement outlines.
7. Check that the outlines match empty cells before enabling AUTO.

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
python3 scripts/apply-v060-fixes.py
cd BlockBlastHelper
gradle assembleDebug
```

## Limitations

GitHub Actions confirms compilation and packaging; it cannot emulate your phone's real screen capture or touch gestures. The reader remains calibrated against the supplied 691×1536 game layout, so other screen layouts may need further calibration. Check the numbered outlines before enabling AUTO. AUTO stops if a move does not appear to register.

Screenshots are processed locally on device and are not uploaded to an external server.
