# Block Blast Helper v1.0.0

Android helper for Block Blast with automatic board scans, shape-by-shape move guidance, labelled tray pieces, and optional one-piece-at-a-time AUTO.

## v1.0.0 changes

- The rainbow overlay remains visible while scanning. The detector samples board-cell centers and reads tray blocks in a separate lower-screen region, so hiding the guide for every scan is unnecessary and caused visible blinking.
- Identical board states no longer reset the hint view on each scan.
- Draws a 1, 2, or 3 badge directly beside the detected anchor tile of each of the three bottom tray pieces.
- Keeps only the first actionable placement highlighted. Once it is placed, the app scans the changed board and calculates the next piece's placement.
- Uses a straight center-to-center AUTO drag instead of a long cubic curve, with a small early-release compensation and a shorter gesture duration.
- Keeps the existing detected tray anchor and one-piece-at-a-time verification.

## First-time setup

1. Install and open the helper.
2. Choose the installed Block Blast app.
3. Start screen capture and grant Android's screen-capture permission.
4. Enable the helper's Accessibility service.
5. Grant display-over-other-apps permission.
6. Open Block Blast. The helper reads the board and the three tray pieces automatically.
7. Confirm the three number badges and the single rainbow placement outline before enabling AUTO.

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
python3 scripts/apply-v070-crash-resilience.py
python3 scripts/apply-v080-recognition-speed.py
python3 scripts/apply-v090-actionable-guides.py
python3 scripts/apply-v100-stable-guides.py
cd BlockBlastHelper
gradle assembleDebug
```

## Limitations

The tray detector is calibrated for the supplied 8×8 board and three-piece tray layout. Other skins, screen ratios, and game UI layouts may need calibration. GitHub Actions confirms compilation and packaging but cannot verify real touch gestures on the user's phone. Confirm the active numbered piece and target outline before enabling AUTO. The small early-release adjustment is a tuning measure and may need device-specific refinement.

Screenshots are processed locally on device and are not uploaded to an external server.
