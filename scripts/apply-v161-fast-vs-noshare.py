from pathlib import Path

repo_root = Path(__file__).resolve().parent
if repo_root.name == "scripts":
    repo_root = repo_root.parent
app = repo_root / "BlockBlastHelper/app"
pkg = app / "src/main/java/com/example/blockblasthelper"

def once(src, old, new, label):
    count = src.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return src.replace(old, new, 1)

# Android AccessibilityService.takeScreenshot is rate-limited to ~1000 ms.
# Keep the no-share mode above that limit; the continuous MediaProjection path
# is the fast mode for gameplay that needs multiple frames per second.
f = pkg / "AutoAccessibilityService.kt"
a = f.read_text()
a = once(
    a,
"""            // Block Blast reacts quickly to piece drops; Sudoku OCR is heavier,
            // so keep its cadence lower while still checking for new entries.
            val interval = if (HelperMode.isSudoku(this@AutoAccessibilityService)) 850L else 320L
""",
"""            // Android rate-limits AccessibilityService.takeScreenshot to about
            // one request per second. Keep a small margin to avoid error code 3.
            // Use MediaProjection for the faster continuous-frame mode.
            val interval = 1_100L
""",
    "respect Android screenshot request interval limit"
)
f.write_text(a)

# MediaProjection/ImageReader is the continuous capture path. Process up to ~8 fps;
# the board scanner consumes only fresh timestamps and downsizes each frame centrally.
f = pkg / "CaptureService.kt"
c = f.read_text()
c = once(
    c,
"""                    if (now - lastBitmapBuildAtMs < 350L) {
""",
"""                    if (now - lastBitmapBuildAtMs < 120L) {
""",
    "increase MediaProjection frame rate to about 8 fps"
)
f.write_text(c)

# Make the choice explicit in the app: no-share remains the default/recording-friendly
# mode; fast capture is a user-approved MediaProjection session.
f = pkg / "MainActivity.kt"
m = f.read_text()
m = once(
    m,
"""        content.addView(actionButton("เริ่มอ่านโดยไม่เปิดแชร์หน้าจอ (Android 11+)") { startNoShareCapture() }, marginTop = 16)
        content.addView(actionButton("สำรองเท่านั้น: อ่านแบบแชร์หน้าจอ") { requestScreenCapture() }, marginTop = 8)
""",
"""        content.addView(actionButton("โหมดไม่แชร์จอ • ประหยัดสิทธิ์จับภาพ (~1 FPS)") { startNoShareCapture() }, marginTop = 16)
        content.addView(actionButton("โหมดเร็ว • ภาพต่อเนื่อง (~8 FPS, ต้องอนุญาตจับภาพ)") { requestScreenCapture() }, marginTop = 8)
""",
    "label both reader modes accurately"
)
m = m.replace(
    "เริ่ม Accessibility Screenshot แล้ว • ไม่ใช้ MediaProjection • เปิดเกมที่เลือกเพื่อเริ่มอ่าน",
    "โหมดไม่แชร์จอทำงานแล้ว • Android จำกัดภาพประมาณ 1 ภาพ/วินาที • เปิดเกมที่เลือกเพื่อเริ่มอ่าน"
)
m = m.replace(
    "เริ่มอ่านแบบไม่แชร์จอไม่สำเร็จ",
    "เริ่มโหมดไม่แชร์จอไม่สำเร็จ • ตรวจ Accessibility หรือเลือกโหมดเร็ว"
)
m = m.replace(
    "สถานะ: กำลังจับภาพหน้าจอ — เข้าเกมที่เลือกเพื่อเริ่มสแกนอัตโนมัติ",
    "โหมดเร็ว: กำลังรับภาพต่อเนื่องสูงสุดประมาณ 8 FPS — เข้าเกมที่เลือกเพื่อเริ่มสแกน"
)
m = m.replace(
    "เปิดปุ่มลอยและเริ่มอ่านแบบไม่แชร์จอแล้ว • เปิดเกมที่เลือกได้เลย",
    "เปิดปุ่มลอยและโหมดไม่แชร์จอแล้ว • ภาพจะอัปเดตตามข้อจำกัด Android"
)
f.write_text(m)

# Version bump.
build = app / "build.gradle.kts"
g = build.read_text()
if 'versionName = "1.6.0"' not in g:
    raise SystemExit("Expected v1.6.0 base version")
g = g.replace("versionCode = 17", "versionCode = 18").replace('versionName = "1.6.0"', 'versionName = "1.6.1"')
build.write_text(g)

(repo_root / "README.md").write_text("""# Block Blast Helper v1.6.1

## Two capture modes
- **No-share mode** uses Android AccessibilityService.takeScreenshot. AOSP Android rate-limits this API to about one request per second, so the helper now requests every 1.1 seconds rather than repeatedly triggering screenshot interval errors. This mode does not start a MediaProjection share session and is suitable when the user needs the phone's separate screen recorder.
- **Fast mode** uses Android MediaProjection + ImageReader and processes up to about 8 frames per second. Android requires the system screen-capture consent flow for this mode. The helper still downsizes each frame to at most 720×1600, analyses only new frame timestamps, rejects stale plans, and serializes drag gestures.

## Real-time loop and AUTO
- The overlay polls at 120 ms and analyses only new frames.
- AUTO validates the frame timestamp immediately before dragging.
- Drag duration adapts to distance (480–760 ms), with one gesture at a time and a re-read after every placement.
- Do not run no-share and MediaProjection capture simultaneously. Starting one mode stops the other.

## Expected behaviour
Fast mode is intended for users prioritizing responsiveness. No-share mode prioritizes avoiding a screen-sharing session; its frame rate is constrained by Android itself and cannot match a continuous video stream.
""")

print("Applied v1.6.1: correct Android no-share screenshot rate limit and add an explicit fast MediaProjection mode (~8 fps).")
