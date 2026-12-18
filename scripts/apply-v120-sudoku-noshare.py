from pathlib import Path
import re

repo_root = Path(__file__).resolve().parent
if repo_root.name == "scripts":
    repo_root = repo_root.parent
app = repo_root / "BlockBlastHelper/app"
pkg = app / "src/main/java/com/example/blockblasthelper"

def replace_once(src, old, new, label):
    count = src.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return src.replace(old, new, 1)

def kt(src):
    return src.replace("${", "$" + "{")

# Shared mode setting.
(pkg / "HelperMode.kt").write_text("""package com.example.blockblasthelper

import android.content.Context

object HelperMode {
    private const val PREFS = "block_blast_helper"
    private const val KEY_MODE = "helper_mode"
    const val BLOCK = "block"
    const val SUDOKU6 = "sudoku6"

    fun current(context: Context): String =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_MODE, BLOCK) ?: BLOCK

    fun isSudoku(context: Context): Boolean = current(context) == SUDOKU6

    fun toggle(context: Context): String {
        val next = if (isSudoku(context)) BLOCK else SUDOKU6
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(KEY_MODE, next).apply()
        return next
    }

    fun label(context: Context): String =
        if (isSudoku(context)) "โหมด Sudoku 6×6" else "โหมด Block Blast"
}
""")

# Common plan supports both 8x8 Block Blast and a single 6x6 Sudoku hint.
solver = pkg / "GameSolver.kt"
s = solver.read_text()
s = replace_once(s,
"""        val stateSignature: String,
        val trayPieces: List<Piece> = emptyList()
    )
""",
"""        val stateSignature: String,
        val trayPieces: List<Piece> = emptyList(),
        val boardRows: Int = 8,
        val boardCols: Int = 8,
        val gameMode: String = "block",
        val hintRow: Int = -1,
        val hintCol: Int = -1,
        val hintValue: Int = 0
    )
""", "extend plan metadata")
solver.write_text(s)

# More permissive threshold for the textured green tiles in the uploaded long-piece screenshots.
v110 = repo_root / "scripts/apply-v110-grid-recognition.py"
v = v110.read_text()
v = replace_once(v, "        val threshold = 165f", "        val threshold = 145f", "lower tray threshold for green textured skin")
v110.write_text(v)

# Sudoku 6x6 OCR, 2x3 validation, unique-solution check, and one best-cell recommendation.
sudoku = r"""package com.example.blockblasthelper

import android.graphics.Bitmap
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import java.util.concurrent.TimeUnit
import kotlin.math.min

object SudokuSolver {
    private val recognizer by lazy { TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS) }

    fun solve(bitmap: Bitmap): GameSolver.Plan {
        val screenW = bitmap.width.toFloat()
        val screenH = bitmap.height.toFloat()
        val side = min(screenW * 0.956f, screenH * 0.435f)
        if (side < 300f) return emptyPlan("ขนาดหน้าจอไม่ตรงกับ Sudoku 6×6")

        val left = ((screenW - side) / 2f).toInt().coerceIn(0, bitmap.width - 1)
        val top = (screenH * 0.242f).toInt().coerceIn(0, bitmap.height - 1)
        val size = side.toInt().coerceAtMost(min(bitmap.width - left, bitmap.height - top))
        if (size < 300) return emptyPlan("ไม่พบพื้นที่กระดาน Sudoku")

        val crop = Bitmap.createBitmap(bitmap, left, top, size, size)
        val values = Array(6) { IntArray(6) }
        var recognized = 0
        try {
            val result = Tasks.await(
                recognizer.process(InputImage.fromBitmap(crop, 0)),
                5,
                TimeUnit.SECONDS
            )
            val cellSize = size / 6f
            for (block in result.textBlocks) {
                for (line in block.lines) {
                    for (element in line.elements) {
                        val digit = element.text.trim().toIntOrNull() ?: continue
                        if (digit !in 1..6) continue
                        val bounds = element.boundingBox ?: continue
                        val col = (((bounds.left + bounds.right) / 2f) / cellSize).toInt()
                        val row = (((bounds.top + bounds.bottom) / 2f) / cellSize).toInt()
                        if (row !in 0..5 || col !in 0..5) continue
                        if (values[row][col] == 0) {
                            values[row][col] = digit
                            recognized++
                        }
                    }
                }
            }
        } catch (error: Exception) {
            return emptyPlan("อ่านตัวเลข Sudoku ไม่สำเร็จ: " + (error.message ?: "OCR ยังไม่พร้อม"))
        } finally {
            crop.recycle()
        }

        val cellSize = size / 6f
        val leftF = left.toFloat()
        val topF = top.toFloat()
        val signature = values.joinToString("|") { row -> row.joinToString("") }

        if (recognized < 6) {
            return makePlan(values, leftF, topF, cellSize,
                "อ่านตัวเลขได้ $recognized ช่อง • กรุณาให้เห็นกระดาน 6×6 ชัดเจน")
        }

        val duplicate = findDuplicate(values)
        if (duplicate != null) {
            return makePlan(values, leftF, topF, cellSize,
                "พบเลข ${duplicate.value} ซ้ำที่แถว ${duplicate.row + 1}, คอลัมน์ ${duplicate.col + 1} (${duplicate.reason}) • แก้เลขที่ผิดก่อน")
        }

        val solved = solveUnique(values)
        if (solved.count == 0 || solved.solution == null) {
            return makePlan(values, leftF, topF, cellSize,
                "ตัวเลขที่อ่านได้ไม่มีคำตอบ Sudoku ที่ถูกกติกา • ตรวจตัวเลขก่อน")
        }
        if (solved.count > 1) {
            return makePlan(values, leftF, topF, cellSize,
                "พบหลายคำตอบ • ยังไม่แนะนำเพื่อป้องกันการใส่เลขผิด")
        }

        val cell = chooseBestCell(values) ?: return makePlan(
            values, leftF, topF, cellSize, "Sudoku นี้กรอกครบแล้ว"
        )
        val value = solved.solution[cell.first][cell.second]
        return GameSolver.Plan(
            moves = emptyList(),
            summary = "Sudoku แนะนำช่องเดียว: แถว ${cell.first + 1}, คอลัมน์ ${cell.second + 1} ใส่เลข ${value}\nอ่านได้ ${recognized}/36 ช่อง • กติกาแถว คอลัมน์ และกลุ่ม 2×3 ผ่าน",
            boardLeft = leftF,
            boardTop = topF,
            cellSize = cellSize,
            stateSignature = signature,
            boardRows = 6,
            boardCols = 6,
            gameMode = HelperMode.SUDOKU6,
            hintRow = cell.first,
            hintCol = cell.second,
            hintValue = value
        )
    }

    private data class Duplicate(val row: Int, val col: Int, val value: Int, val reason: String)
    private data class SolveResult(val count: Int, val solution: Array<IntArray>?)

    private fun findDuplicate(board: Array<IntArray>): Duplicate? {
        for (r in 0..5) {
            val seen = mutableSetOf<Int>()
            for (c in 0..5) {
                val value = board[r][c]
                if (value != 0 && !seen.add(value)) return Duplicate(r, c, value, "แถวเดียวกัน")
            }
        }
        for (c in 0..5) {
            val seen = mutableSetOf<Int>()
            for (r in 0..5) {
                val value = board[r][c]
                if (value != 0 && !seen.add(value)) return Duplicate(r, c, value, "คอลัมน์เดียวกัน")
            }
        }
        for (r0 in 0..4 step 2) for (c0 in 0..3 step 3) {
            val seen = mutableSetOf<Int>()
            for (r in r0 until r0 + 2) for (c in c0 until c0 + 3) {
                val value = board[r][c]
                if (value != 0 && !seen.add(value)) return Duplicate(r, c, value, "กลุ่ม 2×3")
            }
        }
        return null
    }

    private fun candidates(board: Array<IntArray>, row: Int, col: Int): List<Int> {
        val used = mutableSetOf<Int>()
        for (i in 0..5) {
            used.add(board[row][i])
            used.add(board[i][col])
        }
        val row0 = (row / 2) * 2
        val col0 = (col / 3) * 3
        for (r in row0 until row0 + 2) for (c in col0 until col0 + 3) used.add(board[r][c])
        return (1..6).filter { it !in used }
    }

    private fun solveUnique(input: Array<IntArray>): SolveResult {
        val board = Array(6) { input[it].copyOf() }
        var count = 0
        var first: Array<IntArray>? = null

        fun visit() {
            if (count >= 2) return
            var bestRow = -1
            var bestCol = -1
            var bestOptions: List<Int> = emptyList()
            for (r in 0..5) for (c in 0..5) {
                if (board[r][c] != 0) continue
                val options = candidates(board, r, c)
                if (options.isEmpty()) return
                if (bestRow == -1 || options.size < bestOptions.size) {
                    bestRow = r
                    bestCol = c
                    bestOptions = options
                }
            }
            if (bestRow == -1) {
                count++
                if (first == null) first = Array(6) { board[it].copyOf() }
                return
            }
            for (value in bestOptions) {
                board[bestRow][bestCol] = value
                visit()
                board[bestRow][bestCol] = 0
                if (count >= 2) return
            }
        }
        visit()
        return SolveResult(count, first)
    }

    private fun chooseBestCell(board: Array<IntArray>): Pair<Int, Int>? {
        var best: Pair<Int, Int>? = null
        var minCount = Int.MAX_VALUE
        for (r in 0..5) for (c in 0..5) {
            if (board[r][c] != 0) continue
            val count = candidates(board, r, c).size
            if (count > 0 && count < minCount) {
                minCount = count
                best = r to c
            }
        }
        return best
    }

    private fun makePlan(
        board: Array<IntArray>,
        left: Float,
        top: Float,
        cellSize: Float,
        message: String
    ): GameSolver.Plan = GameSolver.Plan(
        moves = emptyList(),
        summary = message,
        boardLeft = left,
        boardTop = top,
        cellSize = cellSize,
        stateSignature = board.joinToString("|") { it.joinToString("") },
        boardRows = 6,
        boardCols = 6,
        gameMode = HelperMode.SUDOKU6
    )

    private fun emptyPlan(message: String): GameSolver.Plan = GameSolver.Plan(
        moves = emptyList(),
        summary = message,
        boardLeft = 0f,
        boardTop = 0f,
        cellSize = 0f,
        stateSignature = message,
        boardRows = 6,
        boardCols = 6,
        gameMode = HelperMode.SUDOKU6
    )
}
"""
(pkg / "SudokuSolver.kt").write_text(kt(sudoku))

# ML Kit current Latin recognizer package.
gradle = app / "build.gradle.kts"
g = gradle.read_text()
dependency = 'implementation("com.google.android.gms:play-services-mlkit-text-recognition:19.0.2")'
if dependency not in g:
    if "dependencies {" in g:
        g = re.sub(r"dependencies\s*\{", "dependencies {\n    " + dependency, g, count=1)
    else:
        g += "\n\ndependencies {\n    " + dependency + "\n}\n"
gradle.write_text(g)

# Set screenshot capability on the existing accessibility service metadata.
config = app / "src/main/res/xml/accessibility_service_config.xml"
config.parent.mkdir(parents=True, exist_ok=True)
if config.exists():
    xml = config.read_text()
    if "canTakeScreenshot" not in xml:
        xml = re.sub(r"<accessibility-service\b",
                     '<accessibility-service android:canTakeScreenshot="true"', xml, count=1)
    config.write_text(xml)
else:
    config.write_text("""<?xml version="1.0" encoding="utf-8"?>
<accessibility-service xmlns:android="http://schemas.android.com/apk/res/android"
    android:accessibilityEventTypes="typeWindowStateChanged|typeWindowsChanged"
    android:accessibilityFeedbackType="feedbackGeneric"
    android:canRetrieveWindowContent="true"
    android:canTakeScreenshot="true"
    android:notificationTimeout="100"
    android:description="@string/accessibility_service_description" />
""")

# Allow Accessibility screenshots to publish frames into the existing analysis pipeline.
capture = pkg / "CaptureService.kt"
c = capture.read_text()
c = replace_once(c,
"""        @Volatile var isCapturing: Boolean = false
            private set
        private val bitmapLock = Any()

        fun getLatestFrame(): Bitmap? = synchronized(bitmapLock) {
""",
"""        @Volatile var isCapturing: Boolean = false
            private set
        @Volatile private var accessibilityCaptureMode = false
        private val bitmapLock = Any()

        fun startAccessibilityCapture() {
            accessibilityCaptureMode = true
            isCapturing = true
            synchronized(bitmapLock) {
                latestBitmap?.let { if (!it.isRecycled) it.recycle() }
                latestBitmap = null
                lastFrameAtMs = 0L
            }
        }

        fun publishAccessibilityFrame(bitmap: Bitmap) {
            if (!accessibilityCaptureMode) {
                if (!bitmap.isRecycled) bitmap.recycle()
                return
            }
            setLatestFrame(bitmap)
            isCapturing = true
        }

        fun stopAccessibilityCapture() {
            accessibilityCaptureMode = false
            isCapturing = false
            synchronized(bitmapLock) {
                latestBitmap?.let { if (!it.isRecycled) it.recycle() }
                latestBitmap = null
                lastFrameAtMs = 0L
            }
        }

        fun getLatestFrame(): Bitmap? = synchronized(bitmapLock) {
""", "accessibility frame bridge")
c = replace_once(c,
"""    override fun onDestroy() {
        isCapturing = false
""",
"""    override fun onDestroy() {
        if (!accessibilityCaptureMode) isCapturing = false
""", "preserve active accessibility mode")
c = replace_once(c,
"""        synchronized(bitmapLock) {
            latestBitmap?.let { if (!it.isRecycled) it.recycle() }
            latestBitmap = null
            lastFrameAtMs = 0L
        }
""",
"""        if (!accessibilityCaptureMode) {
            synchronized(bitmapLock) {
                latestBitmap?.let { if (!it.isRecycled) it.recycle() }
                latestBitmap = null
                lastFrameAtMs = 0L
            }
        }
""", "do not clear accessibility frames on projection service destroy")
capture.write_text(c)

# Accessibility screenshot capture at a throttled rate. Android API 30+; local-only frames.
access = pkg / "AutoAccessibilityService.kt"
a = access.read_text()
a = a.replace("import android.accessibilityservice.AccessibilityService\n",
              "import android.accessibilityservice.AccessibilityService\nimport android.graphics.Bitmap\nimport android.os.Build\nimport android.view.Display\nimport java.util.concurrent.Executor\n")
a = replace_once(a,
"""    private val mainHandler = Handler(Looper.getMainLooper())

    override fun onServiceConnected() {
""",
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

    fun stopNoShareCapture() {
        noShareCaptureEnabled = false
        screenshotInFlight = false
        mainHandler.removeCallbacks(noShareCaptureLoop)
        CaptureService.stopAccessibilityCapture()
    }

    private fun requestAccessibilityScreenshot() {
        if (Build.VERSION.SDK_INT < 30 || screenshotInFlight || !noShareCaptureEnabled) return
        screenshotInFlight = true
        val executor = Executor { command -> mainHandler.post(command) }
        try {
            takeScreenshot(Display.DEFAULT_DISPLAY, executor, object : TakeScreenshotCallback() {
                override fun onSuccess(screenshot: ScreenshotResult) {
                    screenshotInFlight = false
                    if (!noShareCaptureEnabled) return
                    val buffer = screenshot.hardwareBuffer
                    var wrapped: Bitmap? = null
                    try {
                        wrapped = Bitmap.wrapHardwareBuffer(buffer, screenshot.colorSpace)
                        val software = wrapped?.copy(Bitmap.Config.ARGB_8888, false)
                        if (software != null) CaptureService.publishAccessibilityFrame(software)
                    } catch (_: Exception) {
                    } finally {
                        try { wrapped?.recycle() } catch (_: Exception) {}
                        try { buffer.close() } catch (_: Exception) {}
                    }
                }

                override fun onFailure(errorCode: Int) {
                    screenshotInFlight = false
                }
            })
        } catch (_: Exception) {
            screenshotInFlight = false
        }
    }

    override fun onServiceConnected() {
""", "add no-share screenshot loop")
a = replace_once(a,
"""    override fun onInterrupt() = Unit
""",
"""    override fun onInterrupt() {
        stopNoShareCapture()
    }
""", "stop on accessibility interruption")
a = replace_once(a,
"""    override fun onDestroy() {
        if (instance === this) instance = null
""",
"""    override fun onDestroy() {
        stopNoShareCapture()
        if (instance === this) instance = null
""", "stop no-share loop on destroy")
access.write_text(a)

# MainActivity: mode chooser + no-share capture.
main = pkg / "MainActivity.kt"
m = main.read_text()
m = replace_once(m,
"""        content.addView(selectedGame, marginTop = 4)
        content.addView(actionButton("เลือกเกม Block Blast") { showGamePicker() }, marginTop = 12)
""",
"""        content.addView(selectedGame, marginTop = 4)
        val modeButton = actionButton(HelperMode.label(this)) { }
        modeButton.setOnClickListener {
            HelperMode.toggle(this)
            modeButton.text = HelperMode.label(this)
            status.text = "เปลี่ยนโหมดแล้ว • เข้า More Games > Sudoku เมื่อเลือก Sudoku"
        }
        content.addView(modeButton, marginTop = 10)
        content.addView(actionButton("เลือกเกม Block Blast") { showGamePicker() }, marginTop = 12)
""", "add mode selector")
m = replace_once(m,
"""        content.addView(actionButton("เริ่มอ่านหน้าจอแบบเรียลไทม์") { requestScreenCapture() }, marginTop = 16)
""",
"""        content.addView(actionButton("เริ่มอ่านโดยไม่เปิดแชร์หน้าจอ (Android 11+)") { startNoShareCapture() }, marginTop = 16)
        content.addView(actionButton("เริ่มอ่านแบบแชร์หน้าจอ (สำรอง)") { requestScreenCapture() }, marginTop = 8)
""", "add no-share and fallback capture")
m = replace_once(m,
"""        content.addView(actionButton("หยุดระบบอ่านและปุ่มลอย") {
            stopService(Intent(this, OverlayService::class.java))
""",
"""        content.addView(actionButton("หยุดระบบอ่านและปุ่มลอย") {
            AutoAccessibilityService.instance?.stopNoShareCapture()
            stopService(Intent(this, OverlayService::class.java))
""", "stop capture sources")
m = replace_once(m,
"""        content.addView(actionButton("หยุดระบบอ่านและปุ่มลอย") {
            AutoAccessibilityService.instance?.stopNoShareCapture()
            stopService(Intent(this, OverlayService::class.java))
            stopService(Intent(this, CaptureService::class.java))
""",
"""        content.addView(actionButton("หยุดระบบอ่านและปุ่มลอย") {
            AutoAccessibilityService.instance?.stopNoShareCapture()
            stopService(Intent(this, OverlayService::class.java))
            stopService(Intent(this, CaptureService::class.java))
""", "stop both source modes")
# Insert capture method immediately before requestScreenCapture.
marker = "    private fun requestScreenCapture() {"
if m.count(marker) != 1:
    raise SystemExit("MainActivity no-share method insertion point missing")
helpers = """    private fun startNoShareCapture() {
        if (Build.VERSION.SDK_INT < 30) {
            status.text = "Android รุ่นนี้ยังไม่รองรับโหมดไม่แชร์จอ • ใช้โหมดสำรองแทน"
            return
        }
        val service = AutoAccessibilityService.instance
        if (service == null) {
            status.text = "ต้องเปิด Accessibility ของ Block Blast Helper ก่อน"
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            return
        }
        stopService(Intent(this, CaptureService::class.java))
        if (Settings.canDrawOverlays(this)) startService(Intent(this, OverlayService::class.java))
        status.text = if (service.startNoShareCapture()) {
            "กำลังอ่านผ่าน Accessibility • ไม่ใช้ MediaProjection • บันทึกหน้าจอแยกได้"
        } else {
            "เริ่มอ่านแบบไม่แชร์จอไม่สำเร็จ"
        }
    }

"""
m = m.replace(marker, helpers + marker, 1)
m = replace_once(m,
"""    private fun requestScreenCapture() {
        if (GameTarget.selectedPackage(this) == null) {
""",
"""    private fun requestScreenCapture() {
        AutoAccessibilityService.instance?.stopNoShareCapture()
        if (GameTarget.selectedPackage(this) == null) {
""", "stop no-share before projection")
main.write_text(m)

# Overlay: route scans according to selected mode, add toggle, render one Sudoku cell,
# and prevent AUTO from activating in Sudoku mode.
overlay = pkg / "OverlayService.kt"
o = overlay.read_text()
o = replace_once(o,
"""    private var autoButton: Button? = null
    private var plan: GameSolver.Plan? = null
""",
"""    private var autoButton: Button? = null
    private var modeButton: Button? = null
    private var plan: GameSolver.Plan? = null
""", "overlay mode button field")
o = replace_once(o,
"""        firstRow.addView(hintButton)

        controls = LinearLayout(this).apply {
""",
"""        firstRow.addView(hintButton)
        val modeRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        val modeToggle = makeButton(HelperMode.label(this)) { }
        modeButton = modeToggle
        modeToggle.setOnClickListener { toggleGameMode(modeToggle) }
        modeRow.addView(modeToggle)

        controls = LinearLayout(this).apply {
""", "overlay mode row")
o = replace_once(o,
"""            addView(firstRow)
        }
""",
"""            addView(firstRow)
            addView(modeRow)
        }
""", "add mode row to panel")
o = o.replace("GameSolver.solve(bitmap)", "if (HelperMode.isSudoku(this@OverlayService)) SudokuSolver.solve(bitmap) else GameSolver.solve(bitmap)")
if o.count("SudokuSolver.solve(bitmap)") != 2:
    raise SystemExit("Expected both active scan paths to use Sudoku mode dispatch")
o = replace_once(o,
"""    private fun toggleMenu() {
        menuExpanded = !menuExpanded
        controls.visibility = if (menuExpanded) View.VISIBLE else View.GONE
    }

""",
"""    private fun toggleMenu() {
        menuExpanded = !menuExpanded
        controls.visibility = if (menuExpanded) View.VISIBLE else View.GONE
    }

    private fun toggleGameMode(button: Button) {
        val selected = HelperMode.toggle(this)
        button.text = HelperMode.label(this)
        autoMode = false
        autoButton?.text = "AUTO: ปิด"
        plan = null
        planCreatedAt = 0L
        hintView?.updatePlan(null)
        lastScanRequestAt = 0L
        setStatus(if (selected == HelperMode.SUDOKU6) {
            "โหมด Sudoku 6×6 • เปิด More Games > Sudoku ในเกม"
        } else {
            "โหมด Block Blast • AUTO ใช้ได้กับกระดาน Classic"
        })
        if (targetIsForeground) mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 100L)
    }

""", "add overlay mode switch")
o = replace_once(o,
"""        fun updatePlan(value: GameSolver.Plan?) {
            val old = currentPlan
            val unchanged = old?.stateSignature == value?.stateSignature &&
                old?.moves?.firstOrNull() == value?.moves?.firstOrNull() &&
                old?.trayPieces?.map { Triple(it.index, it.cells, it.sourceAnchorX to it.sourceAnchorY) } == value?.trayPieces?.map { Triple(it.index, it.cells, it.sourceAnchorX to it.sourceAnchorY) }
""",
"""        fun updatePlan(value: GameSolver.Plan?) {
            val old = currentPlan
            val unchanged = old?.stateSignature == value?.stateSignature &&
                old?.moves?.firstOrNull() == value?.moves?.firstOrNull() &&
                old?.trayPieces?.map { Triple(it.index, it.cells, it.sourceAnchorX to it.sourceAnchorY) } == value?.trayPieces?.map { Triple(it.index, it.cells, it.sourceAnchorX to it.sourceAnchorY) } &&
                old?.gameMode == value?.gameMode && old?.hintRow == value?.hintRow &&
                old?.hintCol == value?.hintCol && old?.hintValue == value?.hintValue
""", "compare Sudoku hint states")
o = replace_once(o,
"""            canvas.clipRect(
                active.boardLeft,
                active.boardTop,
                active.boardLeft + cell * 8f,
                active.boardTop + cell * 8f
            )
            for ((index, move) in active.moves.take(1).withIndex()) {
""",
"""            canvas.clipRect(
                active.boardLeft,
                active.boardTop,
                active.boardLeft + cell * active.boardCols,
                active.boardTop + cell * active.boardRows
            )
            if (active.gameMode == HelperMode.SUDOKU6) {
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
            for ((index, move) in active.moves.take(1).withIndex()) {
""", "render single Sudoku cell suggestion")
o = replace_once(o,
"""    private fun toggleAutoMode(button: Button) {
        autoMode = !autoMode
""",
"""    private fun toggleAutoMode(button: Button) {
        if (HelperMode.isSudoku(this)) {
            autoMode = false
            button.text = "AUTO: ปิด"
            setStatus("โหมด Sudoku แนะนำทีละช่อง • ใส่เลขเองเพื่อป้องกันค่าผิด")
            return
        }
        autoMode = !autoMode
""", "disable Sudoku auto")
o = replace_once(o,
"""    private fun runAuto() {
        if (serviceDestroyed) return
""",
"""    private fun runAuto() {
        if (serviceDestroyed || HelperMode.isSudoku(this)) return
""", "guard runAuto for Sudoku")
overlay.write_text(o)

# README documents actual workflow and constraints.
readme = repo_root / "README.md"
readme.write_text("""# Block Blast Helper v1.2.0

## v1.2.0
- Lowers the textured green tray face threshold so 4/5-cell straight bars and darker cells are not dropped.
- Keeps the 5×5 tray lattice, supporting horizontal/vertical bars up to five cells and connected L/Z/zig-zag pieces.
- Adds Sudoku 6×6 mode for the Sudoku entry under More Games. On-device ML Kit OCR reads digits, validates rows, columns and 2×3 boxes, checks for a unique solution, then shows one best cell/value only. If digits conflict, OCR is incomplete, or the puzzle is ambiguous, it does not guess.
- Adds no-MediaProjection screen reading on Android 11+ using AccessibilityService.takeScreenshot. It avoids the system screen-sharing consent dialog so a separate screen recorder can run. Accessibility permission is still required.
- Sudoku AUTO is disabled; the helper shows one highlighted cell and the number to enter manually.

## Use
1. Install the helper, select the Block Blast app, and enable Accessibility plus overlay permission.
2. Choose Block Blast or Sudoku 6×6 mode in the helper panel.
3. For no-share reading, use **เริ่มอ่านโดยไม่เปิดแชร์หน้าจอ** (Android 11+). Open Classic or More Games > Sudoku in the game.
4. Block Blast: check the single numbered recommendation before AUTO.
5. Sudoku: follow the single highlighted cell and enter its number manually.

All screenshot analysis is performed locally on the device.
""")

# Bump app version.
g = gradle.read_text()
if 'versionName = "1.1.0"' not in g:
    raise SystemExit("Expected 1.1.0 base version")
g = g.replace("versionCode = 11", "versionCode = 12").replace('versionName = "1.1.0"', 'versionName = "1.2.0"')
gradle.write_text(g)

print("Applied v1.2.0: long-piece threshold, Sudoku 6x6 OCR, one-hint overlay, and no-share Accessibility capture.")
