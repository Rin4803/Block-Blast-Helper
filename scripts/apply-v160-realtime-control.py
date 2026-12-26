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

# 1) Centralize downscaling in CaptureService. Keep enough detail for 8x8 tiles
#    and 6x6 OCR while reducing per-frame allocation/copy cost on 1080p+ displays.
f = pkg / "CaptureService.kt"
s = f.read_text()
s = once(
    s,
"""        private const val CHANNEL_ID = "screen_capture_channel"

        @Volatile private var latestBitmap: Bitmap? = null
""",
"""        private const val CHANNEL_ID = "screen_capture_channel"
        private const val ANALYSIS_MAX_WIDTH = 720
        private const val ANALYSIS_MAX_HEIGHT = 1600

        @Volatile private var latestBitmap: Bitmap? = null
""",
    "add analysis frame bounds"
)
s = once(
    s,
"""        fun getLatestFrame(): Bitmap? = synchronized(bitmapLock) {
            latestBitmap?.copy(Bitmap.Config.ARGB_8888, false)
        }

        fun latestFrameAtMs(): Long = synchronized(bitmapLock) { lastFrameAtMs }
""",
"""        fun getLatestFrame(): Bitmap? = synchronized(bitmapLock) {
            latestBitmap?.copy(Bitmap.Config.ARGB_8888, false)
        }

        // Atomically return a frame copy and the timestamp belonging to that exact
        // frame. The scanner can now reject duplicate/stale frames instead of
        // repeatedly analysing the same screenshot.
        fun getLatestFrameSnapshot(): Pair<Bitmap, Long>? = synchronized(bitmapLock) {
            val source = latestBitmap ?: return@synchronized null
            val copy = source.copy(Bitmap.Config.ARGB_8888, false) ?: return@synchronized null
            copy to lastFrameAtMs
        }

        fun latestFrameAtMs(): Long = synchronized(bitmapLock) { lastFrameAtMs }
""",
    "add atomic frame snapshot"
)
s = once(
    s,
"""        private fun setLatestFrame(bitmap: Bitmap) = synchronized(bitmapLock) {
            val previous = latestBitmap
            latestBitmap = bitmap
            lastFrameAtMs = SystemClock.elapsedRealtime()
            if (previous != null && !previous.isRecycled) previous.recycle()
        }
""",
"""        private fun setLatestFrame(bitmap: Bitmap) = synchronized(bitmapLock) {
            val scale = minOf(
                1f,
                ANALYSIS_MAX_WIDTH.toFloat() / bitmap.width,
                ANALYSIS_MAX_HEIGHT.toFloat() / bitmap.height
            )
            val normalized = if (scale < 0.999f) {
                val width = (bitmap.width * scale).toInt().coerceAtLeast(1)
                val height = (bitmap.height * scale).toInt().coerceAtLeast(1)
                Bitmap.createScaledBitmap(bitmap, width, height, false).also {
                    if (it !== bitmap && !bitmap.isRecycled) bitmap.recycle()
                }
            } else bitmap

            val previous = latestBitmap
            latestBitmap = normalized
            lastFrameAtMs = SystemClock.elapsedRealtime()
            if (previous != null && previous !== normalized && !previous.isRecycled) previous.recycle()
        }
""",
    "downscale every capture source before publishing"
)
# Add required minOf is a Kotlin stdlib function, no import needed.
f.write_text(s)

# 2) Accessibility capture: raise Block Blast cadence, keep Sudoku OCR cadence modest.
f = pkg / "AutoAccessibilityService.kt"
a = f.read_text()
a = once(
    a,
"""            val interval = if (HelperMode.isSudoku(this@AutoAccessibilityService)) 1_200L else 650L
""",
"""            // Block Blast reacts quickly to piece drops; Sudoku OCR is heavier,
            // so keep its cadence lower while still checking for new entries.
            val interval = if (HelperMode.isSudoku(this@AutoAccessibilityService)) 850L else 320L
""",
    "increase no-share capture cadence"
)
# Prevent overlapping gestures and give each call a single completion callback.
a = a.replace(
    "import java.util.concurrent.Executors" + chr(10),
    "import java.util.concurrent.Executors" + chr(10) + "import java.util.concurrent.atomic.AtomicBoolean" + chr(10)
)
a = once(
    a,
"""    @Volatile private var noShareStatus = "ยังไม่ได้เริ่มอ่านผ่าน Accessibility"
""",
"""    @Volatile private var noShareStatus = "ยังไม่ได้เริ่มอ่านผ่าน Accessibility"
    private val gestureInFlight = AtomicBoolean(false)
""",
    "add gesture in-flight lock"
)
a = once(
    a,
"""    fun performMoves(moves: List<GameSolver.Move>, onFinished: (Boolean) -> Unit) {
        if (moves.isEmpty()) {
            onFinished(false)
            return
        }
        runMoveAt(moves, 0, onFinished)
    }
""",
"""    fun performMoves(moves: List<GameSolver.Move>, onFinished: (Boolean) -> Unit) {
        if (moves.isEmpty() || !gestureInFlight.compareAndSet(false, true)) {
            onFinished(false)
            return
        }
        runMoveAt(moves, 0) { success ->
            gestureInFlight.set(false)
            onFinished(success)
        }
    }
""",
    "serialize all dispatched game gestures"
)
a = once(
    a,
"""        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 1_100))
            .build()
        val accepted = dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                // Give the game time to snap the piece and complete line-clearing animation.
                mainHandler.postDelayed({ runMoveAt(moves, index + 1, onFinished) }, 600)
            }
""",
"""        val distance = kotlin.math.hypot(
            (targetX - sourceX).toDouble(),
            (targetY - sourceY).toDouble()
        ).toFloat()
        // Short drags finish sooner; long drags retain enough dwell time for the
        // game to pick up the tray piece and snap it into a board cell.
        val durationMs = (distance / 2.7f + 260f).toLong().coerceIn(480L, 760L)
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, durationMs))
            .build()
        val accepted = dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                // Let the game process finger-up and start its placement animation.
                mainHandler.postDelayed({ runMoveAt(moves, index + 1, onFinished) }, 170L)
            }
""",
    "use distance-aware responsive drag and shorter settle"
)
a = once(
    a,
"""    override fun onDestroy() {
        stopNoShareCapture()
        screenshotExecutor.shutdownNow()
""",
"""    override fun onDestroy() {
        stopNoShareCapture()
        gestureInFlight.set(false)
        screenshotExecutor.shutdownNow()
""",
    "reset gesture lock on destroy"
)
f.write_text(a)

# 3) Overlay: poll more often, but analyse only a genuinely new frame.
f = pkg / "OverlayService.kt"
o = f.read_text()
o = once(
    o,
"""    private var lastScanRequestAt = 0L
    private var lastMessage = ""
""",
"""    private var lastScanRequestAt = 0L
    private var lastSubmittedFrameAtMs = 0L
    private var planFrameTimestamp = 0L
    private var lastMessage = ""
""",
    "track submitted and displayed plan frames"
)
o = once(
    o,
"""            if (!serviceDestroyed) mainHandler.postDelayed(this, 350L)
""",
"""            if (!serviceDestroyed) mainHandler.postDelayed(this, 120L)
""",
    "poll UI state more frequently"
)
# Reset the fresh-frame cursor when returning to the game, allowing the next capture
# to be consumed immediately instead of waiting for an unrelated time interval.
o = once(
    o,
"""                setStatus("กำลังตรวจภาพเกม...")
                lastScanRequestAt = 0L
""",
"""                setStatus("กำลังตรวจภาพเกม...")
                lastScanRequestAt = 0L
                lastSubmittedFrameAtMs = 0L
""",
    "reset scan cursor on foreground entry"
)
old_poll = """            } else {
                val scanInterval = if (HelperMode.isSudoku(this)) 1_300L else 450L
                if (System.currentTimeMillis() - lastScanRequestAt >= scanInterval && !autoRunning) {
                    scanBoard(isRealtime = true)
                }
            }
"""
new_poll = """            } else {
                val scanInterval = if (HelperMode.isSudoku(this)) 600L else 100L
                val newestFrameAt = CaptureService.latestFrameAtMs()
                if (newestFrameAt > lastSubmittedFrameAtMs &&
                    System.currentTimeMillis() - lastScanRequestAt >= scanInterval &&
                    !autoRunning && !analyzing.get()
                ) {
                    scanBoard(isRealtime = true)
                }
            }
"""
o = once(o, old_poll, new_poll, "scan only fresh frame timestamps")
# Use atomic timestamp+bitmap snapshot; mark submitted timestamp to avoid reading it twice.
o = once(
    o,
"""        lastScanRequestAt = System.currentTimeMillis()
        if (!CaptureService.isCapturing || CaptureService.frameAgeMs() > 2_500L) {
""",
"""        if (!CaptureService.isCapturing || CaptureService.frameAgeMs() > 1_800L) {
""",
    "reject stale frames before reading"
)
o = once(
    o,
"""        val previousSudokuPlan = if (HelperMode.isSudoku(this)) plan else null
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
                        SudokuSolver.solve(bitmap, previousSudokuPlan) else GameSolver.solve(bitmap)
                    if (!serviceDestroyed) mainHandler.post { handleScanResult(result, isRealtime) }
""",
"""        val previousSudokuPlan = if (HelperMode.isSudoku(this)) plan else null
        val snapshot = CaptureService.getLatestFrameSnapshot()
        if (snapshot == null || snapshot.second <= lastSubmittedFrameAtMs) {
            snapshot?.first?.let { if (!it.isRecycled) it.recycle() }
            analyzing.set(false)
            return
        }
        val bitmap = snapshot.first
        val frameTimestamp = snapshot.second
        lastSubmittedFrameAtMs = frameTimestamp
        lastScanRequestAt = System.currentTimeMillis()
        try {
            analyzer.execute {
                try {
                    val result = if (HelperMode.isSudoku(this@OverlayService))
                        SudokuSolver.solve(bitmap, previousSudokuPlan) else GameSolver.solve(bitmap)
                    if (!serviceDestroyed) mainHandler.post {
                        handleScanResult(result, isRealtime, frameTimestamp)
                    }
""",
    "use atomic fresh frame snapshot"
)
o = once(
    o,
"""    private fun handleScanResult(result: GameSolver.Plan, isRealtime: Boolean) {
        if (serviceDestroyed || !(targetIsForeground || !isRealtime)) return

""",
"""    private fun handleScanResult(result: GameSolver.Plan, isRealtime: Boolean, frameTimestamp: Long) {
        if (serviceDestroyed || !(targetIsForeground || !isRealtime)) return
        val maxFrameLag = if (result.gameMode == HelperMode.SUDOKU6) 1_600L else 700L
        if (CaptureService.latestFrameAtMs() - frameTimestamp > maxFrameLag) {
            // A newer screenshot arrived while analysis was running. Discard the
            // stale recommendation and let the next loop analyse the newest frame.
            return
        }

""",
    "discard outdated solver results"
)
o = once(
    o,
"""        if (System.currentTimeMillis() - planCreatedAt > 4_000L) {
            plan = null
            setStatus("แผนเก่าแล้ว กำลังอ่านกระดานใหม่ก่อนวาง")
            scanBoard(isRealtime = true)
            return
        }
""",
"""        val newestFrameAt = CaptureService.latestFrameAtMs()
        if (System.currentTimeMillis() - planCreatedAt > 4_000L ||
            planFrameTimestamp == 0L || newestFrameAt - planFrameTimestamp > 750L
        ) {
            plan = null
            planFrameTimestamp = 0L
            setStatus("ภาพล่าสุดเปลี่ยนแล้ว • อ่านเฟรมล่าสุดก่อนสั่งลาก")
            scanBoard(isRealtime = true)
            return
        }
""",
    "reject stale plan before AUTO drag"
)

o = once(
    o,
"""        autoRunning = true
        lastAutoSignature = current.stateSignature
""",
"""        autoRunning = true
        planFrameTimestamp = 0L
        lastAutoSignature = current.stateSignature
""",
    "clear used plan frame before drag"
)

# AUTO moves should use the newest result; shorten post-gesture recheck to match faster
# frame capture while still allowing the game to process the drop.
o = once(
    o,
"""            if (autoMode && targetIsForeground) mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 900L)
""",
"""            if (autoMode && targetIsForeground) mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 220L)
""",
    "recheck quickly after drag"
)
# Add short instrumentation to status for real scan/gesture responsiveness.
o = once(
    o,
"""        plan = result
        planCreatedAt = System.currentTimeMillis()
        hintView?.updatePlan(if (hintsEnabled) result else null)
""",
"""        plan = result
        planCreatedAt = System.currentTimeMillis()
        planFrameTimestamp = frameTimestamp
        hintView?.updatePlan(if (hintsEnabled) result else null)
""",
    "bind plan to exact analysed frame"
)
# Rainbow guide should update at ~20fps rather than ~9fps without changing placement.
o = once(
    o,
"""            postInvalidateDelayed(110L)
""",
"""            postInvalidateDelayed(50L)
""",
    "smoother overlay frame cadence"
)
f.write_text(o)

# 4) Release notes and version.
build = app / "build.gradle.kts"
g = build.read_text()
if 'versionName = "1.5.0"' not in g:
    raise SystemExit("Expected v1.5.0 base version")
g = g.replace("versionCode = 16", "versionCode = 17").replace('versionName = "1.5.0"', 'versionName = "1.6.0"')
build.write_text(g)

(repo_root / "README.md").write_text("""# Block Blast Helper v1.6.0

## Real-time responsiveness and control
- Accessibility screenshots are captured every 320 ms in Block Blast mode and every 850 ms for Sudoku OCR.
- All capture sources normalize large frames to at most 720×1600 before analysis. The normalized frame dimensions are retained so AUTO drag coordinates are scaled to the actual display.
- The scanner polls at 120 ms but only analyses a frame with a new capture timestamp. It no longer spends CPU re-reading the same screenshot while waiting for a new one.
- A screenshot and its timestamp are copied atomically. If a newer frame arrives while the solver is running, the stale result is discarded rather than shown or acted on.
- AUTO uses a serialized gesture lock so two drag commands cannot overlap. Drag duration adapts to distance (480–760 ms) and the post-drop wait was reduced to 170 ms. The board is re-read before the next piece.
- Rainbow overlay animation refreshes at 20 frames per second.

## Notes
The game remains the authority on whether a move succeeded. AUTO does not blindly execute the remaining simulated moves; it waits for a fresh board state after each placement. This is slower than a blind multi-drag sequence, but prevents cascading errors when the game clears rows or rejects a drop.
""")

print("Applied v1.6.0: fresh-frame-only scanning, downscaled processing, adaptive serialized drag gestures, and faster feedback loop.")
