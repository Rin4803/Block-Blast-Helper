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

# 1) Fix overlapping/oversized Block Blast outlines. The old tray detector selected
#    the lattice phase with the largest cell count, even when a point sat in the gap
#    between adjacent tray tiles. Prefer dense, bright tile-centre samples.
f = pkg / "GameSolver.kt"
s = f.read_text()
s = once(
    s,
"""            var bestCount = -1
            var bestStrength = -1f
""",
"""            var bestQualityScore = Float.NEGATIVE_INFINITY
""",
    "replace max-count tray phase selector"
)
old = """                    val found = mutableListOf<Pair<Cell, Float>>()
                    var strength = 0f

                    for (rowOffset in -2..2) {
                        for (colOffset in -2..2) {
                            val centerX = slotCenters[slot] + phaseX + colOffset * pitch
                            val centerY = trayCenterY + phaseY + rowOffset * pitch
                            val peak = sampleTrayPeak(bitmap, centerX, centerY, pitch * 0.22f)
                            if (peak > threshold) {
                                found.add(Cell(rowOffset + 2, colOffset + 2) to peak)
                                strength += peak - threshold
                            }
                        }
                    }

                    // Count cells first; use colour strength only to break ties.
                    if (found.size > bestCount ||
                        (found.size == bestCount && strength > bestStrength)
                    ) {
                        bestCount = found.size
                        bestStrength = strength
                        bestCells = found.map { it.first }
                        val anchor = bestCells.minWithOrNull(
                            compareBy<Cell> { it.r }.thenBy { it.c }
                        )
                        if (anchor != null) {
                            bestAnchorX = slotCenters[slot] + phaseX + (anchor.c - 2) * pitch
                            bestAnchorY = trayCenterY + phaseY + (anchor.r - 2) * pitch
                        }
                    }
"""
new = """                    val found = mutableListOf<Pair<Cell, Float>>()

                    for (rowOffset in -2..2) {
                        for (colOffset in -2..2) {
                            val centerX = slotCenters[slot] + phaseX + colOffset * pitch
                            val centerY = trayCenterY + phaseY + rowOffset * pitch
                            val peak = sampleTrayPeak(bitmap, centerX, centerY, pitch * 0.22f)
                            if (peak > threshold) {
                                found.add(Cell(rowOffset + 2, colOffset + 2) to peak)
                            }
                        }
                    }

                    // A grid point falling in the narrow gap between two tiles can
                    // produce a weak false-positive cell. Score the whole candidate
                    // by both its cell count and the mean brightness of tile centres.
                    // The cubic quality term makes a true 2x2 (four bright centres)
                    // beat a false 2x3 (six weaker edge/gap samples), while still
                    // preferring a genuine 3x3 over smaller partial detections.
                    if (found.isNotEmpty()) {
                        val meanPeak = found.sumOf { it.second.toDouble() }.toFloat() / found.size
                        val qualityScore = found.size.toFloat() * meanPeak * meanPeak * meanPeak
                        if (qualityScore > bestQualityScore) {
                            bestQualityScore = qualityScore
                            bestCells = found.map { it.first }
                            val anchor = bestCells.minWithOrNull(
                                compareBy<Cell> { it.r }.thenBy { it.c }
                            )
                            if (anchor != null) {
                                bestAnchorX = slotCenters[slot] + phaseX + (anchor.c - 2) * pitch
                                bestAnchorY = trayCenterY + phaseY + (anchor.r - 2) * pitch
                            }
                        }
                    }
"""
s = once(s, old, new, "score tray phase by centre-sample quality")
f.write_text(s)

# 2) Sudoku OCR strips only the helper's own blue answer lettering from previously
#    highlighted empty cells. This lets repeated screenshots detect a number the user
#    has just entered without hiding/showing the full guide on every capture.
f = pkg / "SudokuSolver.kt"
u = f.read_text()
u = once(
    u,
"""    fun solve(bitmap: Bitmap): GameSolver.Plan {
""",
"""    fun solve(bitmap: Bitmap, previousPlan: GameSolver.Plan? = null): GameSolver.Plan {
""",
    "accept previous Sudoku answer overlay for OCR masking"
)
u = once(
    u,
"""        val crop = Bitmap.createBitmap(bitmap, left, top, size, size)
        val values = Array(6) { IntArray(6) }
        var recognized = 0
        try {
            val result = Tasks.await(
                recognizer.process(InputImage.fromBitmap(crop, 0)),
""",
"""        val working = bitmap.copy(Bitmap.Config.ARGB_8888, true)
        erasePreviousBlueAnswerDigits(working, previousPlan)
        val crop = Bitmap.createBitmap(working, left, top, size, size)
        val values = Array(6) { IntArray(6) }
        var recognized = 0
        try {
            val result = Tasks.await(
                recognizer.process(InputImage.fromBitmap(crop, 0)),
""",
    "preprocess Sudoku screenshot before OCR"
)
u = once(
    u,
"""        } finally {
            crop.recycle()
        }

        val cellSize = size / 6f
""",
"""        } finally {
            crop.recycle()
            working.recycle()
        }

        val cellSize = size / 6f
""",
    "release working OCR bitmap"
)
# Store the recognized clues even for incomplete/invalid OCR passes. Overlay manager
# uses this to tell a genuinely changed puzzle from a one-frame OCR miss.
u = once(
    u,
"""        gameMode = HelperMode.SUDOKU6
    )

    private fun emptyPlan(message: String): GameSolver.Plan = GameSolver.Plan(
""",
"""        gameMode = HelperMode.SUDOKU6,
        sudokuGiven = board.map { it.toList() }
    )

    private fun emptyPlan(message: String): GameSolver.Plan = GameSolver.Plan(
""",
    "preserve recognized Sudoku clues on incomplete plan"
)
# Insert the overlay text mask helper before the duplicate checker.
marker = "    private data class Duplicate("
helper = """    private fun erasePreviousBlueAnswerDigits(
        frame: Bitmap,
        previousPlan: GameSolver.Plan?
    ) {
        val given = previousPlan?.sudokuGiven ?: return
        if (previousPlan.gameMode != HelperMode.SUDOKU6 || given.size != 6 ||
            previousPlan.sudokuSolution.size != 6 || previousPlan.cellSize <= 0f
        ) return

        val cell = previousPlan.cellSize
        for (r in 0 until 6) for (c in 0 until 6) {
            // The Helper only draws answer text in cells that were empty in the
            // previous OCR result. Original clues and newly entered brown digits
            // are not blue and therefore remain untouched.
            if (given[r].getOrNull(c) != 0) continue
            val left = (previousPlan.boardLeft + c * cell + cell * 0.13f).toInt().coerceIn(0, frame.width - 1)
            val right = (previousPlan.boardLeft + (c + 1) * cell - cell * 0.13f).toInt().coerceIn(left + 1, frame.width)
            val top = (previousPlan.boardTop + r * cell + cell * 0.13f).toInt().coerceIn(0, frame.height - 1)
            val bottom = (previousPlan.boardTop + (r + 1) * cell - cell * 0.13f).toInt().coerceIn(top + 1, frame.height)

            for (y in top until bottom) {
                for (x in left until right) {
                    val color = frame.getPixel(x, y)
                    val red = (color shr 16) and 0xFF
                    val green = (color shr 8) and 0xFF
                    val blue = color and 0xFF
                    // The answer glyph is #155B9A (blue). Game digits are dark brown.
                    // Replace blue/anti-aliased blue pixels with the nearby pale board
                    // tint so ML Kit cannot read the Helper's own answer as a clue.
                    if (blue > 105 && blue > red * 1.8f && blue > green * 1.28f) {
                        frame.setPixel(x, y, 0xFFEAF0F5.toInt())
                    }
                }
            }
        }
    }

"""
if u.count(marker) != 1:
    raise SystemExit("Sudoku helper insertion point missing")
u = u.replace(marker, helper + marker, 1)
f.write_text(u)

# 3) Keep Sudoku screenshots/recognition running. Stable plans are no longer used to
#    stop the capture loop; the OCR mask above prevents self-reading and plan updates
#    remain stable when the board state is unchanged.
f = pkg / "AutoAccessibilityService.kt"
a = f.read_text()
old = """            val sudokuAnswerIsStable = HelperMode.isSudoku(this@AutoAccessibilityService) &&
                OverlayService.hasSudokuAnswerVisible()
            if (target != null && foreground == target) {
                // A solved Sudoku overlay is a stable answer sheet. Re-capturing it
                // would OCR our own blue answer labels and cause a hide/show flicker.
                if (!sudokuAnswerIsStable && !screenshotInFlight) requestAccessibilityScreenshot()
                if (sudokuAnswerIsStable) noShareStatus = "Sudoku เฉลยพร้อมแล้ว • คงคำตอบไว้จนกดสแกนใหม่"
            } else {
"""
new = """            if (target != null && foreground == target) {
                // Keep capturing even after a Sudoku answer is shown. SudokuSolver
                // masks only the Helper's blue glyphs, so new user-entered digits,
                // newly started puzzles, and changed boards can be detected live.
                if (!screenshotInFlight) requestAccessibilityScreenshot()
            } else {
"""
a = once(a, old, new, "continue no-share captures for Sudoku")
f.write_text(a)

# 4) Overlay polling re-scans Sudoku at a measured interval, but leaves the previous
#    answer visible while the next frame is being analysed. Only a changed board replaces it.
f = pkg / "OverlayService.kt"
o = f.read_text()
old = """        if (active) {
            if (HelperMode.isSudoku(this) && plan?.sudokuSolution?.size == 6) {
                gameState.text = "พบ Sudoku แล้ว • แสดงเฉลยค้างไว้"
                // Do not repeatedly OCR the helper's own answer overlay.
            } else if (!CaptureService.isCapturing) {
                setStatus("พบเกมแล้ว แต่ยังไม่ได้เปิดสิทธิ์จับภาพหน้าจอ")
            } else if (CaptureService.frameAgeMs() > 2_500L) {
                val detail = AutoAccessibilityService.instance?.noShareCaptureStatus()
                setStatus(detail?.takeIf { it.isNotBlank() } ?: "กำลังรอภาพหน้าจอจาก Android...")
            } else if (System.currentTimeMillis() - lastScanRequestAt >= 450L && !autoRunning) {
                scanBoard(isRealtime = true)
            }
"""
new = """        if (active) {
            val sudokuSolved = HelperMode.isSudoku(this) && plan?.sudokuSolution?.size == 6
            if (sudokuSolved) gameState.text = "พบ Sudoku แล้ว • ตรวจช่องที่คุณกรอกต่อเนื่อง"
            if (!CaptureService.isCapturing) {
                setStatus("พบเกมแล้ว แต่ยังไม่ได้เปิดระบบอ่านหน้าจอ")
            } else if (CaptureService.frameAgeMs() > 2_500L) {
                val detail = AutoAccessibilityService.instance?.noShareCaptureStatus()
                setStatus(detail?.takeIf { it.isNotBlank() } ?: "กำลังรอภาพหน้าจอจาก Android...")
            } else {
                val scanInterval = if (HelperMode.isSudoku(this)) 1_300L else 450L
                if (System.currentTimeMillis() - lastScanRequestAt >= scanInterval && !autoRunning) {
                    scanBoard(isRealtime = true)
                }
            }
"""
o = once(o, old, new, "resume live Sudoku board scans")
# Capture previous plan before worker thread starts so its blue answer glyphs can be masked.
o = once(o,
"""        val bitmap = CaptureService.getLatestFrame()
        if (bitmap == null) {
""",
"""        val previousSudokuPlan = if (HelperMode.isSudoku(this)) plan else null
        val bitmap = CaptureService.getLatestFrame()
        if (bitmap == null) {
""", "snapshot previous Sudoku solution for OCR mask")
o = once(o,
"""                    val result = if (HelperMode.isSudoku(this@OverlayService))
                        SudokuSolver.solve(bitmap) else GameSolver.solve(bitmap)
""",
"""                    val result = if (HelperMode.isSudoku(this@OverlayService))
                        SudokuSolver.solve(bitmap, previousSudokuPlan) else GameSolver.solve(bitmap)
""", "pass previous answer to Sudoku OCR")

# Add a two-frame confirmation when a solved Sudoku suddenly becomes unreadable/invalid.
# Correctly entered digits that form a valid board are accepted immediately; a genuinely
# new invalid/empty screen clears the old answer only after two matching reads.
o = once(o,
"""    private var hintTemporarilyHidden = false
    private var planCreatedAt = 0L
""",
"""    private var hintTemporarilyHidden = false
    private var pendingSudokuSignature: String? = null
    private var pendingSudokuRepeatCount = 0
    private var planCreatedAt = 0L
""", "add Sudoku board-change confirmation")
anchor = """    private fun handleScanResult(result: GameSolver.Plan, isRealtime: Boolean) {
        if (serviceDestroyed || !(targetIsForeground || !isRealtime)) return
"""
insert = """    private fun handleScanResult(result: GameSolver.Plan, isRealtime: Boolean) {
        if (serviceDestroyed || !(targetIsForeground || !isRealtime)) return

        if (result.gameMode == HelperMode.SUDOKU6) {
            val previous = plan
            val previousHasAnswer = previous?.sudokuSolution?.size == 6
            val newHasAnswer = result.sudokuSolution.size == 6
            if (newHasAnswer) {
                pendingSudokuSignature = null
                pendingSudokuRepeatCount = 0
            } else if (previousHasAnswer && result.stateSignature != previous?.stateSignature) {
                if (pendingSudokuSignature == result.stateSignature) {
                    pendingSudokuRepeatCount++
                } else {
                    pendingSudokuSignature = result.stateSignature
                    pendingSudokuRepeatCount = 1
                }
                if (pendingSudokuRepeatCount < 2) {
                    setStatus("กระดานเปลี่ยน • ตรวจยืนยันอีกภาพก่อนล้างเฉลยเดิม...")
                    mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 1_250L)
                    return
                }
                pendingSudokuSignature = null
                pendingSudokuRepeatCount = 0
            } else if (previousHasAnswer && result.stateSignature == previous?.stateSignature) {
                // Same puzzle signature but OCR did not recover the unique answer:
                // preserve the existing answer rather than flashing it off.
                setStatus("กระดาน Sudoku ยังเหมือนเดิม • คงเฉลยไว้")
                return
            }
        }
"""
o = once(o, anchor, insert, "add stable Sudoku result gating")
# Compare sudoku clue matrices in equality to make changed cells invalidate once.
o = once(o,
"""                old?.sudokuGiven == value?.sudokuGiven && old?.sudokuSolution == value?.sudokuSolution
""",
"""                old?.sudokuGiven == value?.sudokuGiven && old?.sudokuSolution == value?.sudokuSolution
""", "retain Sudoku plan equality")
f.write_text(o)

# 5) Release version.
gfile = app / "build.gradle.kts"
g = gfile.read_text()
if 'versionName = "1.4.1"' not in g:
    raise SystemExit("Expected base version 1.4.1")
g = g.replace("versionCode = 15", "versionCode = 16").replace('versionName = "1.4.1"', 'versionName = "1.5.0"')
gfile.write_text(g)

(repo_root / "README.md").write_text("""# Block Blast Helper v1.5.0

## v1.5.0 fixes
- Block Blast tray-shape detection now scores the colour strength of sampled tile centres as well as the detected cell count. It avoids treating the narrow gap between two adjacent tray blocks as an additional tile (the supplied 2×2 piece was previously misread as 2×3).
- Sudoku no-share capture and OCR continue after a solution appears. Previous blue answer glyphs drawn by the Helper are masked before OCR; the game’s brown digits remain readable.
- When a user enters a correct Sudoku digit, a fresh scan updates the givens and removes that cell from the answer overlay. New Sudoku boards are detected automatically without pressing Scan.
- The existing answer stays on screen while a new Sudoku frame is analysed. An unreadable or invalid changed board must appear in two consecutive scans before the old answer is cleared, avoiding transient flashes.
- The no-MediaProjection Accessibility screenshot path is unchanged and remains the default on Android 11+.

## Use
Install v1.5.0 over the previous version (same app signing lineage in GitHub Actions). Keep Accessibility and overlay permissions enabled. Open Block Blast Classic or More Games > Sudoku; the selected mode is read automatically. Sudoku answer cells update as you enter numbers. **สแกนใหม่** remains available as a manual fallback.
""")

print("Applied v1.5.0: high-quality tray phase scoring, continuous Sudoku OCR, self-overlay masking and automatic puzzle refresh.")
