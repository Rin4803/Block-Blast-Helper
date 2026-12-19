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

def kt(src):
    return src.replace("${", "$" + "{")

# Enable both required Accessibility capabilities.
xml = app / "src/main/res/xml/accessibility_service_config.xml"
xml.parent.mkdir(parents=True, exist_ok=True)
xml.write_text("""<?xml version="1.0" encoding="utf-8"?>
<accessibility-service xmlns:android="http://schemas.android.com/apk/res/android"
    android:accessibilityEventTypes="typeWindowStateChanged|typeWindowsChanged|typeWindowContentChanged"
    android:accessibilityFeedbackType="feedbackGeneric"
    android:notificationTimeout="100"
    android:canRetrieveWindowContent="true"
    android:canPerformGestures="true"
    android:canTakeScreenshot="true"
    android:description="@string/accessibility_service_description" />
""")

# Ensure the description string exists in this project.
values_dir = app / "src/main/res/values"
values_dir.mkdir(parents=True, exist_ok=True)
strings_file = values_dir / "strings.xml"
if strings_file.exists():
    strings = strings_file.read_text()
    if "accessibility_service_description" not in strings:
        strings = strings.replace("</resources>", '    <string name="accessibility_service_description">Block Blast Helper screen reading and drag assistance</string>\n</resources>')
    strings_file.write_text(strings)
else:
    strings_file.write_text("""<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="accessibility_service_description">Block Blast Helper screen reading and drag assistance</string>
</resources>
""")

# Add display frame dimensions to every move and whole-grid metadata to the plan.
f = pkg / "GameSolver.kt"
s = f.read_text()
s = once(s,
"""        val targetY: Float,
        val cells: List<Cell>
    )
""",
"""        val targetY: Float,
        val cells: List<Cell>,
        val frameWidth: Int = 0,
        val frameHeight: Int = 0
    )
""", "add frame size to Move")
s = once(s,
"""        val hintCol: Int = -1,
        val hintValue: Int = 0
    )
""",
"""        val hintCol: Int = -1,
        val hintValue: Int = 0,
        val sudokuGiven: List<List<Int>> = emptyList(),
        val sudokuSolution: List<List<Int>> = emptyList()
    )
""", "add full Sudoku grids")
s = once(s,
"""        val states = search(board, pieces, boardLeft, boardTop, cellSize)
""",
"""        val states = search(board, pieces, boardLeft, boardTop, cellSize, bitmap.width, bitmap.height)
""", "pass screenshot dimensions")
s = once(s,
"""        initialBoard: Array<BooleanArray>, pieces: List<Piece>,
        boardLeft: Float, boardTop: Float, cellSize: Float
""",
"""        initialBoard: Array<BooleanArray>, pieces: List<Piece>,
        boardLeft: Float, boardTop: Float, cellSize: Float,
        frameWidth: Int, frameHeight: Int
""", "extend search signature")
s = once(s,
"""                    val move = Move(piece.index, r, c, sourceX, sourceY, targetX, targetY, piece.cells)
""",
"""                    val move = Move(
                        piece.index, r, c, sourceX, sourceY, targetX, targetY,
                        piece.cells, frameWidth, frameHeight
                    )
""", "attach frame dimensions")
f.write_text(s)

# Sudoku now returns the whole unique solution instead of a single next cell.
f = pkg / "SudokuSolver.kt"
s = f.read_text()
start = s.index("        val cell = chooseBestCell(values)")
end = s.index("\n    }\n\n    private data class Duplicate", start)
replacement = """        val fullSolution = solved.solution
            ?: return makePlan(values, leftF, topF, cellSize, "ยังสร้างคำตอบ Sudoku ไม่ได้")
        val givenGrid = values.map { it.toList() }
        val solutionGrid = fullSolution.map { it.toList() }
        val solutionText = solutionGrid.joinToString("\\\\n") { row -> row.joinToString(" ") }
        return GameSolver.Plan(
            moves = emptyList(),
            summary = "เฉลย Sudoku ครบทั้งกระดาน (แสดงเฉพาะช่องว่าง)\\\\n$solutionText\\\\nเลขสีฟ้าคือคำตอบที่ต้องเติม • เลขเดิมไม่ถูกเขียนทับ",
            boardLeft = leftF,
            boardTop = topF,
            cellSize = cellSize,
            stateSignature = signature,
            boardRows = 6,
            boardCols = 6,
            gameMode = HelperMode.SUDOKU6,
            sudokuGiven = givenGrid,
            sudokuSolution = solutionGrid
        )"""
s = s[:start] + replacement + s[end:]
start = s.find("    private fun chooseBestCell(")
if start >= 0:
    end = s.index("\n    private fun makePlan(", start)
    s = s[:start] + s[end:]
f.write_text(s)

# AUTO: verify board changes over a longer window; never switch itself off on a
# slow animation or temporary app-window focus loss.
f = pkg / "OverlayService.kt"
o = f.read_text()
o = once(o,
"""    private var lastAutoSignature: String? = null
    private var autoNoProgressCount = 0
""",
"""    private var lastAutoSignature: String? = null
    private var autoNoProgressCount = 0
    private var autoWaitStartedAt = 0L
    private var autoPaused = false
    private var hintTemporarilyHidden = false
""", "add AUTO verification state")
o = once(o, "            maxLines = 5", "            maxLines = 9", "fit whole Sudoku solution")

o = o.replace("""                autoMode = false
                autoButton?.text = "AUTO: ปิด"
                lastAutoSignature = null
                autoNoProgressCount = 0
""", """                // Keep AUTO armed during temporary focus changes; resume on return.
""")
o = o.replace("""            autoMode = false
            autoButton?.text = "AUTO: ปิด"
            lastAutoSignature = null
            autoNoProgressCount = 0
""", """            // Keep AUTO armed during temporary focus changes; resume on return.
""")

start = o.index("    private fun scanBoard(isRealtime: Boolean) {")
end = o.index("    private fun runAuto() {", start)
scan = """    private fun scanBoard(isRealtime: Boolean) {
        if (serviceDestroyed || autoRunning || !analyzing.compareAndSet(false, true)) return
        lastScanRequestAt = System.currentTimeMillis()
        if (!CaptureService.isCapturing || CaptureService.frameAgeMs() > 2_500L) {
            analyzing.set(false)
            if (!isRealtime) {
                val detail = AutoAccessibilityService.instance?.noShareCaptureStatus()
                setStatus(detail?.takeIf { it.isNotBlank() } ?: "ยังไม่มีภาพใหม่ • ตรวจสิทธิ์จับภาพหน้าจอ")
            }
            return
        }
        val bitmap = CaptureService.getLatestFrame()
        if (bitmap == null) {
            analyzing.set(false)
            if (!isRealtime) setStatus("ยังไม่ได้ภาพจาก Android")
            return
        }
        try {
            analyzer.execute {
                try {
                    val result = if (HelperMode.isSudoku(this@OverlayService))
                        SudokuSolver.solve(bitmap) else GameSolver.solve(bitmap)
                    if (!serviceDestroyed) mainHandler.post { handleScanResult(result, isRealtime) }
                } catch (error: Exception) {
                    if (!serviceDestroyed) mainHandler.post {
                        if (!serviceDestroyed && (targetIsForeground || !isRealtime)) {
                            plan = null
                            hintView?.updatePlan(null)
                            setStatus("อ่านกระดานไม่ได้: " + (error.message ?: "ลองเปิดเกมใหม่"))
                        }
                    }
                } finally {
                    if (!bitmap.isRecycled) bitmap.recycle()
                    analyzing.set(false)
                }
            }
        } catch (_: java.util.concurrent.RejectedExecutionException) {
            if (!bitmap.isRecycled) bitmap.recycle()
            analyzing.set(false)
        }
    }

    private fun handleScanResult(result: GameSolver.Plan, isRealtime: Boolean) {
        if (serviceDestroyed || !(targetIsForeground || !isRealtime)) return
        if (autoMode && !HelperMode.isSudoku(this) && lastAutoSignature != null) {
            if (result.stateSignature == lastAutoSignature) {
                autoNoProgressCount += 1
                val waited = if (autoWaitStartedAt == 0L) 0L
                    else System.currentTimeMillis() - autoWaitStartedAt
                if (waited >= 12_000L) {
                    autoPaused = true
                    autoButton?.text = "AUTO: รอ"
                    setStatus("เกมยังไม่เปลี่ยนหลังลาก • AUTO พักรอ แต่ยังไม่ปิดโหมด • แตะ AUTO เพื่อทดลองใหม่")
                    plan = null
                    hintView?.updatePlan(null)
                } else {
                    setStatus("รอเกมวางชิ้นส่วนและจบแอนิเมชัน... ($autoNoProgressCount)")
                    mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 800L)
                }
                return
            }
            lastAutoSignature = null
            autoNoProgressCount = 0
            autoWaitStartedAt = 0L
            autoPaused = false
            autoButton?.text = "AUTO: เปิด"
        } else if (autoPaused && lastAutoSignature != null &&
            result.stateSignature != lastAutoSignature) {
            lastAutoSignature = null
            autoNoProgressCount = 0
            autoWaitStartedAt = 0L
            autoPaused = false
            autoButton?.text = "AUTO: เปิด"
        }
        plan = result
        planCreatedAt = System.currentTimeMillis()
        hintView?.updatePlan(if (hintsEnabled) result else null)
        if (hintsEnabled) setStatus(result.summary)
        if (autoMode && !autoPaused && !HelperMode.isSudoku(this) &&
            targetIsForeground && result.moves.isNotEmpty() && !autoRunning
        ) {
            mainHandler.postDelayed({ runAuto() }, 250L)
        } else if (autoMode && !HelperMode.isSudoku(this) && result.moves.isEmpty()) {
            setStatus("ยังไม่มีตำแหน่งวางที่ถูกต้อง • AUTO คงเปิดไว้และกำลังอ่านต่อ")
        }
    }

"""
o = o[:start] + scan + o[end:]

o = once(o,
"""        autoRunning = true
        lastAutoSignature = current.stateSignature
        plan = null
""",
"""        autoRunning = true
        lastAutoSignature = current.stateSignature
        autoWaitStartedAt = System.currentTimeMillis()
        autoNoProgressCount = 0
        autoPaused = false
        plan = null
""", "start AUTO verify timer")
o = once(o,
"""            if (!success) {
                autoMode = false
                autoButton?.text = "AUTO: ปิด"
                lastAutoSignature = null
                setStatus("ลากไม่สำเร็จ • ปิด AUTO เพื่อให้ตรวจตำแหน่งก่อนลองใหม่")
                return@performMoves
            }
            setStatus("วางแล้ว • กำลังตรวจสอบตำแหน่งจริง...")
            lastScanRequestAt = 0L
            if (autoMode && targetIsForeground) mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 1_050L)
""",
"""            if (!success) {
                autoPaused = true
                autoButton?.text = "AUTO: รอ"
                setStatus("Android ยกเลิกการลาก • AUTO ยังเปิดอยู่แต่พักไว้ • ตรวจ Accessibility/ตำแหน่ง แล้วแตะ AUTO เพื่อทดลองใหม่")
                plan = null
                hintView?.updatePlan(null)
                return@performMoves
            }
            setStatus("ส่งคำสั่งลากแล้ว • รอเกมรับชิ้นส่วน...")
            lastScanRequestAt = 0L
            if (autoMode && targetIsForeground) mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 900L)
""", "retain AUTO on gesture cancellation")
o = once(o,
"""        autoMode = !autoMode
        button.text = if (autoMode) "AUTO: เปิด" else "AUTO: ปิด"
        lastAutoSignature = null
        autoNoProgressCount = 0
""",
"""        autoMode = !autoMode
        autoPaused = false
        autoWaitStartedAt = 0L
        button.text = if (autoMode) "AUTO: เปิด" else "AUTO: ปิด"
        lastAutoSignature = null
        autoNoProgressCount = 0
""", "reset AUTO state on manual toggle")

o = once(o,
"""        fun onForegroundPackageChanged(packageName: String?) {
            instance?.handleForegroundPackageChanged(packageName)
        }
""",
"""        fun onForegroundPackageChanged(packageName: String?) {
            instance?.handleForegroundPackageChanged(packageName)
        }

        fun setCaptureGuideHidden(hidden: Boolean) {
            instance?.setCaptureGuideHiddenInternal(hidden)
        }

        fun hasSudokuAnswerVisible(): Boolean =
            instance?.plan?.sudokuSolution?.isNotEmpty() == true
""", "expose temporary guide hiding")
marker = "    private fun toggleMenu() {"
helper = """    private fun setCaptureGuideHiddenInternal(hidden: Boolean) {
        hintTemporarilyHidden = hidden
        val visible = !hidden && plan != null && hintsEnabled && targetIsForeground
        hintView?.visibility = if (visible) View.VISIBLE else View.INVISIBLE
    }

"""
if o.count(marker) != 1: raise SystemExit("capture hide helper anchor missing")
o = o.replace(marker, helper + marker, 1)
o = once(o,
"""            val desiredVisibility = if (shouldShow) View.VISIBLE else View.GONE
""",
"""            val desiredVisibility = when {
                hintTemporarilyHidden -> View.INVISIBLE
                shouldShow -> View.VISIBLE
                else -> View.GONE
            }
""", "respect hidden guide while screenshot captured")

old_draw = """            if (active.gameMode == HelperMode.SUDOKU6) {
                if (active.hintRow in 0 until active.boardRows && active.hintCol in 0 until active.boardCols) {
                    val left = active.boardLeft + active.hintCol * cell + cell * 0.07f
                    val top = active.boardTop + active.hintRow * cell + cell * 0.07f
                    val rect = RectF(left, top, left + cell * 0.86f, top + cell * 0.86f)
                    val centerX = left + cell * 0.43f
                    val centerY = top + cell * 0.43f
                    val shader = SweepGradient(centerX, centerY, rainbow, null)
                    shader.setLocalMatrix(Matrix().apply { setRotate(phase, centerX, centerY) })
                    glowPaint.shader = shader
                    glowPaint.strokeWidth = cell * 0.12f
                    glowPaint.maskFilter = android.graphics.BlurMaskFilter(cell * 0.08f, android.graphics.BlurMaskFilter.Blur.NORMAL)
                    edgePaint.shader = shader
                    edgePaint.strokeWidth = cell * 0.055f
                    edgePaint.maskFilter = null
                    canvas.drawRoundRect(rect, cell * 0.10f, cell * 0.10f, glowPaint)
                    canvas.drawRoundRect(rect, cell * 0.10f, cell * 0.10f, edgePaint)
                    labelPaint.textSize = cell * 0.38f
                    canvas.drawText(active.hintValue.toString(), centerX, centerY + cell * 0.13f, labelPaint)
                }
                canvas.restore()
                canvas.restore()
                postInvalidateDelayed(110L)
                return
            }
"""
new_draw = """            if (active.gameMode == HelperMode.SUDOKU6) {
                val given = active.sudokuGiven
                val answer = active.sudokuSolution
                if (given.size == 6 && answer.size == 6) {
                    val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                        color = 0xBFE5F3FF.toInt()
                        style = Paint.Style.FILL
                    }
                    val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                        color = 0xFF155B9A.toInt()
                        textAlign = Paint.Align.CENTER
                        textSize = cell * 0.43f
                        typeface = android.graphics.Typeface.create("sans-serif-black", android.graphics.Typeface.BOLD)
                    }
                    for (r in 0 until 6) for (c in 0 until 6) {
                        if (given[r][c] != 0) continue
                        val left = active.boardLeft + c * cell + cell * 0.09f
                        val top = active.boardTop + r * cell + cell * 0.09f
                        val rect = RectF(left, top, left + cell * 0.82f, top + cell * 0.82f)
                        canvas.drawRoundRect(rect, cell * 0.08f, cell * 0.08f, fillPaint)
                        val centerX = left + cell * 0.41f
                        val centerY = top + cell * 0.41f
                        canvas.drawText(answer[r][c].toString(), centerX, centerY + cell * 0.15f, textPaint)
                    }
                }
                canvas.restore()
                canvas.restore()
                return
            }
"""
if o.count(old_draw) != 1: raise SystemExit("old Sudoku one-cell drawing not found")
o = o.replace(old_draw, new_draw, 1)
o = once(o,
"""                old?.hintCol == value?.hintCol && old?.hintValue == value?.hintValue
""",
"""                old?.hintCol == value?.hintCol && old?.hintValue == value?.hintValue &&
                old?.sudokuGiven == value?.sudokuGiven && old?.sudokuSolution == value?.sudokuSolution
""", "compare Sudoku solved grid changes")
f.write_text(o)

# Accessibility: root-window foreground polling, background screenshot processing,
# clear failure messages, and mapping capture coordinates to real display coordinates.
f = pkg / "AutoAccessibilityService.kt"
a = f.read_text()
a = a.replace("import android.view.Display\nimport java.util.concurrent.Executor\n",
              "import android.view.Display\nimport android.graphics.Point\nimport android.view.WindowManager\nimport java.util.concurrent.Executor\nimport java.util.concurrent.Executors\n")
a = once(a,
"""    private val mainHandler = Handler(Looper.getMainLooper())
    @Volatile private var noShareCaptureEnabled = false
    @Volatile private var screenshotInFlight = false

    private val noShareCaptureLoop = object : Runnable {
        override fun run() {
            if (!noShareCaptureEnabled) return
            if (foregroundPackage == GameTarget.selectedPackage(this@AutoAccessibilityService)) {
                requestAccessibilityScreenshot()
            }
            if (noShareCaptureEnabled) mainHandler.postDelayed(this, 650L)
        }
    }

    fun startNoShareCapture(): Boolean {
        if (Build.VERSION.SDK_INT < 30) return false
        noShareCaptureEnabled = true
        CaptureService.startAccessibilityCapture()
        mainHandler.removeCallbacks(noShareCaptureLoop)
        mainHandler.post(noShareCaptureLoop)
        return true
    }
""",
"""    private val mainHandler = Handler(Looper.getMainLooper())
    private val screenshotExecutor = Executors.newSingleThreadExecutor()
    @Volatile private var noShareCaptureEnabled = false
    @Volatile private var screenshotInFlight = false
    @Volatile private var noShareStatus = "ยังไม่ได้เริ่มอ่านผ่าน Accessibility"

    private fun publishForegroundPackage(value: String?) {
        if (value == null || value == foregroundPackage) return
        foregroundPackage = value
        OverlayService.onForegroundPackageChanged(value)
    }

    fun refreshForegroundPackage(): String? {
        val rootPackage = try { rootInActiveWindow?.packageName?.toString() } catch (_: Exception) { null }
        if (!rootPackage.isNullOrBlank()) publishForegroundPackage(rootPackage)
        return rootPackage ?: foregroundPackage
    }

    fun noShareCaptureStatus(): String = noShareStatus

    private val noShareCaptureLoop = object : Runnable {
        override fun run() {
            if (!noShareCaptureEnabled) return
            val target = GameTarget.selectedPackage(this@AutoAccessibilityService)
            val foreground = refreshForegroundPackage()
            if (target != null && foreground == target) {
                if (!screenshotInFlight) requestAccessibilityScreenshot()
            } else {
                noShareStatus = if (target == null) "ยังไม่ได้เลือกเกม"
                    else "รอเปิดเกมที่เลือก • หน้าปัจจุบัน: ${foreground ?: "ยังตรวจไม่พบ"}"
            }
            val interval = if (HelperMode.isSudoku(this@AutoAccessibilityService)) 1_200L else 650L
            if (noShareCaptureEnabled) mainHandler.postDelayed(this, interval)
        }
    }

    fun startNoShareCapture(): Boolean {
        if (Build.VERSION.SDK_INT < 30) {
            noShareStatus = "ต้องใช้ Android 11 ขึ้นไป"
            return false
        }
        if (GameTarget.selectedPackage(this) == null) {
            noShareStatus = "กรุณาเลือกเกมก่อนเริ่มอ่าน"
            return false
        }
        noShareCaptureEnabled = true
        noShareStatus = "กำลังรอเปิดเกมที่เลือก..."
        CaptureService.startAccessibilityCapture()
        mainHandler.removeCallbacks(noShareCaptureLoop)
        mainHandler.post(noShareCaptureLoop)
        return true
    }
""", "add robust no-share loop")
a = once(a,
"""        screenshotInFlight = false
        mainHandler.removeCallbacks(noShareCaptureLoop)
        CaptureService.stopAccessibilityCapture()
""",
"""        screenshotInFlight = false
        mainHandler.removeCallbacks(noShareCaptureLoop)
        OverlayService.setCaptureGuideHidden(false)
        CaptureService.stopAccessibilityCapture()
        noShareStatus = "หยุดอ่านหน้าจอแบบไม่แชร์"
""", "cleanly stop no-share mode")
start = a.index("    private fun requestAccessibilityScreenshot() {")
end = a.index("    override fun onServiceConnected()", start)
shot = """    private fun requestAccessibilityScreenshot() {
        if (Build.VERSION.SDK_INT < 30 || screenshotInFlight || !noShareCaptureEnabled) return
        screenshotInFlight = true
        val hideGuide = HelperMode.isSudoku(this) && OverlayService.hasSudokuAnswerVisible()
        if (hideGuide) OverlayService.setCaptureGuideHidden(true)
        val executor = Executor { command ->
            try { screenshotExecutor.execute(command) } catch (_: Exception) { mainHandler.post(command) }
        }
        try {
            takeScreenshot(Display.DEFAULT_DISPLAY, executor, object : TakeScreenshotCallback {
                override fun onSuccess(screenshot: ScreenshotResult) {
                    try {
                        if (!noShareCaptureEnabled) return
                        val buffer = screenshot.hardwareBuffer
                        var wrapped: Bitmap? = null
                        try {
                            wrapped = Bitmap.wrapHardwareBuffer(buffer, screenshot.colorSpace)
                            val software = wrapped?.copy(Bitmap.Config.ARGB_8888, false)
                            if (software != null) {
                                CaptureService.publishAccessibilityFrame(software)
                                noShareStatus = "อ่านภาพสำเร็จ • Accessibility Screenshot • ${software.width}×${software.height}"
                            } else {
                                noShareStatus = "Android ส่งภาพว่างกลับมา • ลองเริ่มบริการใหม่"
                            }
                        } catch (error: Exception) {
                            noShareStatus = "แปลงภาพหน้าจอไม่สำเร็จ: ${error.message ?: "unknown"}"
                        } finally {
                            try { wrapped?.recycle() } catch (_: Exception) {}
                            try { buffer.close() } catch (_: Exception) {}
                        }
                    } finally {
                        screenshotInFlight = false
                        if (hideGuide) mainHandler.post { OverlayService.setCaptureGuideHidden(false) }
                    }
                }

                override fun onFailure(errorCode: Int) {
                    screenshotInFlight = false
                    noShareStatus = "Android ปฏิเสธการจับภาพ (รหัส ${errorCode}) • ตรวจสิทธิ์ Accessibility Screenshot"
                    if (hideGuide) mainHandler.post { OverlayService.setCaptureGuideHidden(false) }
                }
            })
        } catch (error: Exception) {
            screenshotInFlight = false
            noShareStatus = "เรียก Screenshot API ไม่สำเร็จ: ${error.message ?: "unknown"}"
            if (hideGuide) OverlayService.setCaptureGuideHidden(false)
        }
    }

"""
a = a[:start] + shot + a[end:]
a = once(a,
"""        instance = this
        foregroundPackage = rootInActiveWindow?.packageName?.toString()
        OverlayService.onForegroundPackageChanged(foregroundPackage)
""",
"""        instance = this
        publishForegroundPackage(rootInActiveWindow?.packageName?.toString())
""", "publish initial foreground package")
start = a.index("    override fun onAccessibilityEvent(event: AccessibilityEvent?) {")
end = a.index("    override fun onInterrupt()", start)
event = """    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        val rootPackage = try { rootInActiveWindow?.packageName?.toString() } catch (_: Exception) { null }
        val eventPackage = event?.packageName?.toString()
        val candidate = rootPackage ?: if (
            event?.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED ||
            event?.eventType == AccessibilityEvent.TYPE_WINDOWS_CHANGED
        ) eventPackage else null
        publishForegroundPackage(candidate)
    }

"""
a = a[:start] + event + a[end:]
a = once(a,
"""        val move = moves[index]
        // Drag in a straight line and release at the exact centre of the target
        // anchor cell. Do not apply a percentage offset: even a small offset can
        // snap the piece into an adjacent cell on a tight board.
        val path = Path().apply {
            moveTo(move.sourceX, move.sourceY)
            lineTo(move.targetX, move.targetY)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 900))
""",
"""        val move = moves[index]
        val realSize = Point()
        @Suppress("DEPRECATION")
        (getSystemService(WINDOW_SERVICE) as WindowManager).defaultDisplay.getRealSize(realSize)
        val scaleX = if (move.frameWidth > 0 && realSize.x > 0) realSize.x.toFloat() / move.frameWidth else 1f
        val scaleY = if (move.frameHeight > 0 && realSize.y > 0) realSize.y.toFloat() / move.frameHeight else 1f
        val maxX = (realSize.x - 2).coerceAtLeast(2).toFloat()
        val maxY = (realSize.y - 2).coerceAtLeast(2).toFloat()
        val sourceX = (move.sourceX * scaleX).coerceIn(1f, maxX)
        val sourceY = (move.sourceY * scaleY).coerceIn(1f, maxY)
        val targetX = (move.targetX * scaleX).coerceIn(1f, maxX)
        val targetY = (move.targetY * scaleY).coerceIn(1f, maxY)
        val path = Path().apply {
            moveTo(sourceX, sourceY)
            lineTo(targetX, targetY)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 1_100))
""", "scale gesture coordinates to display")
a = once(a,
"""    override fun onDestroy() {
        stopNoShareCapture()
""",
"""    override fun onDestroy() {
        stopNoShareCapture()
        screenshotExecutor.shutdownNow()
""", "stop screenshot worker")
f.write_text(a)

# Show explicit Accessibility screenshot status in the floating panel.
overlay = pkg / "OverlayService.kt"
o = overlay.read_text()
o = once(o,
"""            } else if (CaptureService.frameAgeMs() > 2_500L) {
                setStatus("กำลังรอภาพหน้าจอจาก Android...")
""",
"""            } else if (CaptureService.frameAgeMs() > 2_500L) {
                val detail = AutoAccessibilityService.instance?.noShareCaptureStatus()
                setStatus(detail?.takeIf { it.isNotBlank() } ?: "กำลังรอภาพหน้าจอจาก Android...")
""", "show no-share capture error/status")
overlay.write_text(o)

main = pkg / "MainActivity.kt"
m = main.read_text()
m = m.replace(
    "กำลังอ่านผ่าน Accessibility • ไม่ใช้ MediaProjection • บันทึกหน้าจอแยกได้",
    "เริ่ม Accessibility Screenshot แล้ว • ไม่ใช้ MediaProjection • เปิดเกมที่เลือกเพื่อเริ่มอ่าน"
)
m = m.replace(
    "เมื่อเข้าเกมที่เลือก ระบบจะอ่านกระดานใหม่ทุกประมาณ 1–2 วินาทีโดยอัตโนมัติ ส่วนการลากบล็อกยังต้องกด AUTO เพื่อป้องกันการวางผิดจังหวะ",
    "เปิด Accessibility และปุ่มลอยก่อน • โหมดไม่แชร์จอใช้ Android 11+ • AUTO จะรอเกมจบแอนิเมชันโดยไม่ปิดเอง • Sudoku แสดงเฉลยครบทั้งกระดาน"
)
main.write_text(m)

# Version bump.
gfile = app / "build.gradle.kts"
g = gfile.read_text()
if 'versionName = "1.2.0"' not in g:
    raise SystemExit("Expected v1.2.0 base version")
g = g.replace("versionCode = 12", "versionCode = 13").replace('versionName = "1.2.0"', 'versionName = "1.3.0"')
gfile.write_text(g)

(repo_root / "README.md").write_text("""# Block Blast Helper v1.3.0

## v1.3.0 fixes
- Accessibility XML explicitly enables both canPerformGestures and canTakeScreenshot.
- AUTO stays armed during game animations and temporary ad/system focus changes. It waits up to 12 seconds for the board/tray to change, then shows AUTO: รอ rather than silently switching off.
- AUTO drag coordinates are scaled from capture-frame dimensions to the real display size, with a longer drag duration.
- Sudoku 6x6 now displays the complete unique solution in all empty cells simultaneously. Existing clues remain unchanged.
- No-share screenshots poll the actual root foreground package, convert frames on a background worker, expose Android screenshot failures in the overlay, and briefly hide the solution overlay during OCR capture so the app does not read its own answer as puzzle clues.
- No-share mode requires Android 11+ and enabled Accessibility. Frames are processed locally.

## Setup
1. Install v1.3.0 and toggle Block Blast Helper Accessibility off/on once so Android reloads gesture and screenshot capabilities.
2. Grant overlay permission and select the game.
3. Start no-share reading on Android 11+ or use MediaProjection fallback.
4. Block Blast: enable AUTO. It remains armed while waiting for the game to settle.
5. Sudoku 6x6: select Sudoku mode. The complete answer is shown in every empty cell, without covering existing clues.
""")

print("Applied v1.3.0: explicit Accessibility capabilities, persistent AUTO, full Sudoku solution and foreground-aware no-share capture.")
