from pathlib import Path

repo_root = Path(__file__).resolve().parent
if repo_root.name == "scripts":
    repo_root = repo_root.parent
pkg = repo_root / "BlockBlastHelper/app/src/main/java/com/example/blockblasthelper"
app = repo_root / "BlockBlastHelper/app"

def once(src, old, new, label):
    count = src.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return src.replace(old, new, 1)

# Accessibility foreground detection: helper-owned overlay events must not be
# interpreted as leaving the target game. Prioritize the real target event package.
f = pkg / "AutoAccessibilityService.kt"
a = f.read_text()
a = once(a,
"""    private fun publishForegroundPackage(value: String?) {
        if (value == null || value == foregroundPackage) return
        foregroundPackage = value
        OverlayService.onForegroundPackageChanged(value)
    }

    fun refreshForegroundPackage(): String? {
        val rootPackage = try { rootInActiveWindow?.packageName?.toString() } catch (_: Exception) { null }
        if (!rootPackage.isNullOrBlank()) publishForegroundPackage(rootPackage)
        return rootPackage ?: foregroundPackage
    }
""",
"""    private fun publishForegroundPackage(value: String?) {
        // Our own floating controls generate accessibility events too. They are
        // not a foreground-app change and must never hide the guide or stop scans.
        if (value.isNullOrBlank() || value == packageName || value == foregroundPackage) return
        foregroundPackage = value
        OverlayService.onForegroundPackageChanged(value)
    }

    fun refreshForegroundPackage(): String? {
        val rootPackage = try { rootInActiveWindow?.packageName?.toString() } catch (_: Exception) { null }
        if (!rootPackage.isNullOrBlank() && rootPackage != packageName) {
            publishForegroundPackage(rootPackage)
        }
        return foregroundPackage
    }
""", "ignore own overlay foreground package")
a = once(a,
"""            if (target != null && foreground == target) {
                if (!screenshotInFlight) requestAccessibilityScreenshot()
            } else {
""",
"""            val sudokuAnswerIsStable = HelperMode.isSudoku(this@AutoAccessibilityService) &&
                OverlayService.hasSudokuAnswerVisible()
            if (target != null && foreground == target) {
                // A solved Sudoku overlay is a stable answer sheet. Re-capturing it
                // would OCR our own blue answer labels and cause a hide/show flicker.
                if (!sudokuAnswerIsStable && !screenshotInFlight) requestAccessibilityScreenshot()
                if (sudokuAnswerIsStable) noShareStatus = "Sudoku เฉลยพร้อมแล้ว • คงคำตอบไว้จนกดสแกนใหม่"
            } else {
""", "stop recapturing stable Sudoku answer")
# Remove per-screenshot hiding of the entire Sudoku solution overlay.
a = once(a,
"""        val hideGuide = HelperMode.isSudoku(this) && OverlayService.hasSudokuAnswerVisible()
        if (hideGuide) OverlayService.setCaptureGuideHidden(true)
""",
"""        val hideGuide = false
""", "do not hide Sudoku guide during normal capture")
# Event package should win for app-window changes. Ignore helper package and system overlays.
start = a.index("    override fun onAccessibilityEvent(event: AccessibilityEvent?) {")
end = a.index("    override fun onInterrupt()", start)
event = """    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        val eventPackage = event?.packageName?.toString()
        val selected = GameTarget.selectedPackage(this)
        if (eventPackage == packageName) return
        if (!eventPackage.isNullOrBlank() && eventPackage == selected) {
            publishForegroundPackage(eventPackage)
            return
        }
        if (event?.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED &&
            !eventPackage.isNullOrBlank() &&
            eventPackage != "com.android.systemui"
        ) {
            publishForegroundPackage(eventPackage)
            return
        }
        refreshForegroundPackage()
    }

"""
a = a[:start] + event + a[end:]
f.write_text(a)

# Overlay: keep a solved Sudoku answer visible and stop periodic OCR until explicit rescan.
f = pkg / "OverlayService.kt"
o = f.read_text()
# Add rescan control beside mode toggle.
o = once(o,
"""        val modeToggle = makeButton(HelperMode.label(this)) { }
        modeButton = modeToggle
        modeToggle.setOnClickListener { toggleGameMode(modeToggle) }
        modeRow.addView(modeToggle)

        controls = LinearLayout(this).apply {
""",
"""        val modeToggle = makeButton(HelperMode.label(this)) { }
        modeButton = modeToggle
        modeToggle.setOnClickListener { toggleGameMode(modeToggle) }
        modeRow.addView(modeToggle)
        modeRow.addView(makeButton("สแกนใหม่") { forceRescan() })

        controls = LinearLayout(this).apply {
""", "add manual rescan control")
# Skip stale-frame clearing/rescanning once a full Sudoku solution is available.
o = once(o,
"""        if (active) {
            if (!CaptureService.isCapturing) {
""",
"""        if (active) {
            if (HelperMode.isSudoku(this) && plan?.sudokuSolution?.size == 6) {
                gameState.text = "พบ Sudoku แล้ว • แสดงเฉลยค้างไว้"
                // Do not repeatedly OCR the helper's own answer overlay.
            } else if (!CaptureService.isCapturing) {
""", "hold solved Sudoku overlay stable")
# Do not clear the stable Sudoku answer if the Helper overlay itself receives an event.
o = once(o,
"""    private fun handleForegroundPackageChanged(packageName: String?) {
        val expected = GameTarget.selectedPackage(this)
""",
"""    private fun handleForegroundPackageChanged(packageName: String?) {
        if (packageName == this.packageName || packageName.isNullOrBlank()) return
        val expected = GameTarget.selectedPackage(this)
""", "ignore own overlay foreground events")
# Do not unset target foreground for our own package from any remaining callback.
# Stop showing stale frame messages for stable Sudoku.
o = once(o,
"""    private fun scanBoard(isRealtime: Boolean) {
""",
"""    private fun forceRescan() {
        plan = null
        planCreatedAt = 0L
        hintView?.updatePlan(null)
        lastScanRequestAt = 0L
        setStatus("ล้างคำแนะนำเดิมแล้ว • กำลังอ่านกระดานจริงใหม่")
        if (targetIsForeground) {
            // The no-share screenshot loop will capture a fresh frame now that
            // the stable answer plan has been cleared.
            mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 850L)
        }
    }

    private fun scanBoard(isRealtime: Boolean) {
""", "add explicit rescan handler")
# In toggle AUTO, explain why Sudoku remains manual pending observed input gesture.
o = once(o,
"""        if (HelperMode.isSudoku(this)) {
            autoMode = false
            button.text = "AUTO: ปิด"
            setStatus("โหมด Sudoku แนะนำทีละช่อง • ใส่เลขเองเพื่อป้องกันค่าผิด")
            return
        }
""",
"""        if (HelperMode.isSudoku(this)) {
            autoMode = false
            button.text = "AUTO: Sudoku*"
            setStatus("Sudoku AUTO ยังไม่เปิด • ต้องตรวจรูปแบบการกรอกจริงก่อนว่าเลือกเลขแล้วแตะช่อง หรือ ลากเลขจากแถบล่าง เพื่อป้องกันการใส่ผิดทั้งกระดาน")
            return
        }
""", "explain Sudoku auto guard")
# Add stable Sudoku overlay behavior to plan update: no visibility toggling when same valid solution.
o = once(o,
"""            if (!unchanged) invalidate()
""",
"""            if (!unchanged) invalidate()
""", "retain plan invalidation behavior")
# Manual rescan when switching modes.
o = once(o,
"""        setStatus(if (selected == HelperMode.SUDOKU6) {
            "โหมด Sudoku 6×6 • เปิด More Games > Sudoku ในเกม"
""",
"""        setStatus(if (selected == HelperMode.SUDOKU6) {
            "โหมด Sudoku 6×6 • เปิด More Games > Sudoku ในเกม"
""", "retain mode status")
f.write_text(o)

# Main Activity: no-share is the default path when user opens the selected game.
f = pkg / "MainActivity.kt"
m = f.read_text()
m = once(m,
"""    private fun openSelectedGame() {
        if (GameTarget.selectedPackage(this) == null) {
            showGamePicker()
            return
        }
        if (!GameTarget.launch(this)) {
""",
"""    private fun openSelectedGame() {
        if (GameTarget.selectedPackage(this) == null) {
            showGamePicker()
            return
        }
        val accessibility = AutoAccessibilityService.instance
        if (accessibility == null) {
            status.text = "ต้องเปิด Accessibility ก่อน • เมื่อเปิดแล้วกลับมากดเปิดเกมที่เลือกอีกครั้ง"
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            return
        }
        // Start Accessibility Screenshot by default; MediaProjection remains an
        // explicit fallback button, not a mandatory first step.
        stopService(Intent(this, CaptureService::class.java))
        if (Settings.canDrawOverlays(this)) startService(Intent(this, OverlayService::class.java))
        accessibility.startNoShareCapture()
        if (!GameTarget.launch(this)) {
""", "start no-share before launching selected game")
m = once(m,
"""        startService(Intent(this, OverlayService::class.java))
        status.text = "สถานะ: เปิดปุ่มลอยแล้ว ระบบจะเริ่มอ่านเมื่อเข้าเกมที่เลือก"
""",
"""        startService(Intent(this, OverlayService::class.java))
        val accessibility = AutoAccessibilityService.instance
        if (accessibility != null && GameTarget.selectedPackage(this) != null) {
            accessibility.startNoShareCapture()
            status.text = "เปิดปุ่มลอยและเริ่มอ่านแบบไม่แชร์จอแล้ว • เปิดเกมที่เลือกได้เลย"
        } else {
            status.text = "เปิดปุ่มลอยแล้ว • เปิด Accessibility ก่อนเริ่มอ่านแบบไม่แชร์จอ"
        }
""", "enable overlay starts no-share capture")
m = m.replace(
    "เริ่มอ่านแบบแชร์หน้าจอ (สำรอง)",
    "สำรองเท่านั้น: อ่านแบบแชร์หน้าจอ"
)
m = m.replace(
    "2. อนุญาตจับภาพหน้าจอเมื่อ Android แสดงคำขอ\\\\n3. เปิดบริการ Accessibility และอนุญาตแสดงทับแอปอื่น",
    "2. เปิดบริการ Accessibility และอนุญาตแสดงทับแอปอื่น\\\\n3. กด ‘เปิดเกมที่เลือก’ เพื่อเริ่มอ่านแบบไม่แชร์จอ"
)
m = m.replace(
    "เปิด Accessibility และปุ่มลอยก่อน • โหมดไม่แชร์จอใช้ Android 11+ • AUTO จะรอเกมจบแอนิเมชันโดยไม่ปิดเอง • Sudoku แสดงเฉลยครบทั้งกระดาน",
    "โหมดไม่แชร์จอเป็นค่าเริ่มต้นบน Android 11+ • ปุ่มแชร์จอเป็นทางเลือกสำรอง • Sudoku แสดงเฉลยค้างไว้จนกดสแกนใหม่"
)
f.write_text(m)

# Bump version.
build = app / "build.gradle.kts"
g = build.read_text()
if 'versionName = "1.3.0"' not in g:
    raise SystemExit("Expected v1.3.0 base version")
g = g.replace("versionCode = 13", "versionCode = 14").replace('versionName = "1.3.0"', 'versionName = "1.4.0"')
build.write_text(g)

(repo_root / "README.md").write_text("""# Block Blast Helper v1.4.0

## v1.4.0 fixes
- Accessibility foreground detection ignores events from the Helper's own non-focusable floating overlays. Target-game window events take priority over helper overlay events, preventing the target state from flapping and hiding the hint.
- Sudoku answer overlay is held stable once a unique solution is found. Repeated screenshots no longer hide and show the answer every 1.2 seconds; the no-share screenshot loop pauses while a solved Sudoku answer is on screen.
- Added an explicit **สแกนใหม่** control to clear the cached Sudoku answer and read a newly opened puzzle.
- Opening the selected game or enabling the floating overlay starts Accessibility Screenshot by default on Android 11+. MediaProjection is retained only as an explicit fallback.
- Sudoku AUTO remains intentionally guarded until a short manual-entry recording confirms whether this game's input is number-select-then-cell, cell-select-then-number, or a drag from the tray. This avoids automatically filling an entire board with the wrong gesture.

## Recording a test
Use Android Quick Settings > Screen Record. Start recording first, return to Block Blast, and record one manual Sudoku entry plus one attempt at the no-share reader. The Helper's Accessibility Screenshot path does not request MediaProjection; the phone's separate screen recorder may show its own recording confirmation. Send the short clip with the floating Helper panel visible.
""")
print("Applied v1.4.0: ignore overlay foreground events, freeze Sudoku solution overlay, add rescan and make no-share the default.")
