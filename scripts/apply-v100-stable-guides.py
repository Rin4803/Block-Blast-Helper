from pathlib import Path

repo_root = Path(__file__).resolve().parent
if repo_root.name == "scripts":
    repo_root = repo_root.parent
root = repo_root / "BlockBlastHelper/app/src/main/java/com/example/blockblasthelper"

def once(src, old, new, label):
    count = src.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return src.replace(old, new, 1)

solver = root / "GameSolver.kt"
s = solver.read_text()
s = once(s,
"""        val stateSignature: String
    )
""",
"""        val stateSignature: String,
        val trayPieces: List<Piece> = emptyList()
    )
""", "add tray pieces to plan")
s = once(s,
"""        if (pieces.isEmpty()) return Plan(emptyList(), "ยังไม่พบชิ้นส่วน • $scanDiagnostic", boardLeft, boardTop, cellSize, stateSignature)
""",
"""        if (pieces.isEmpty()) return Plan(emptyList(), "ยังไม่พบชิ้นส่วน • $scanDiagnostic", boardLeft, boardTop, cellSize, stateSignature, pieces)
""", "keep tray data for empty plan")
s = once(s,
"""        if (best.moves.isEmpty()) return Plan(emptyList(), "ไม่มีชิ้นส่วนใดวางลงกระดานได้ • $scanDiagnostic", boardLeft, boardTop, cellSize, stateSignature)
""",
"""        if (best.moves.isEmpty()) return Plan(emptyList(), "ไม่มีชิ้นส่วนใดวางลงกระดานได้ • $scanDiagnostic", boardLeft, boardTop, cellSize, stateSignature, pieces)
""", "keep tray data when no placement")
s = once(s,
"""        return Plan(best.moves, summary, boardLeft, boardTop, cellSize, stateSignature)
""",
"""        return Plan(best.moves, summary, boardLeft, boardTop, cellSize, stateSignature, pieces)
""", "return all tray pieces")
solver.write_text(s)

overlay = root / "OverlayService.kt"
o = overlay.read_text()
o = once(o,
"""        val wasHintVisible = hintView?.visibility == View.VISIBLE
        if (wasHintVisible) hintView?.visibility = View.GONE
        val frameMarker = if (wasHintVisible) CaptureService.latestFrameAtMs() else 0L
        if (!isRealtime) setStatus("กำลังอ่านกระดานและชิ้นส่วน...")
""",
"""        if (!isRealtime) setStatus("กำลังอ่านกระดานและชิ้นส่วน...")
""", "remove hide overlay during every scan")

start = o.index("        val timeoutAt = SystemClock.elapsedRealtime() + 900L")
end = o.index("    private fun runAuto() {", start)
new_scan_tail = """        val bitmap = CaptureService.getLatestFrame()
        if (bitmap == null) {
            analyzing.set(false)
            if (!isRealtime) setStatus("ยังไม่ได้ภาพจาก Android")
            return
        }
        try {
            analyzer.execute {
                try {
                    val result = GameSolver.solve(bitmap)
                    if (!serviceDestroyed) {
                        mainHandler.post {
                            if (!serviceDestroyed && (targetIsForeground || !isRealtime)) {
                                if (autoMode && targetIsForeground && lastAutoSignature != null &&
                                    result.stateSignature == lastAutoSignature) {
                                    autoNoProgressCount += 1
                                    if (autoNoProgressCount >= 2) {
                                        autoMode = false
                                        autoButton?.text = "AUTO: ปิด"
                                        lastAutoSignature = null
                                        setStatus("กระดานไม่เปลี่ยนหลังวาง • หยุด AUTO เพื่อป้องกันการทำซ้ำ")
                                        plan = result
                                        hintView?.updatePlan(if (hintsEnabled) result else null)
                                    } else {
                                        setStatus("กำลังตรวจซ้ำว่าชิ้นส่วนลงช่องแล้วหรือยัง...")
                                        mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 650L)
                                    }
                                } else {
                                    if (lastAutoSignature != null) {
                                        lastAutoSignature = null
                                        autoNoProgressCount = 0
                                    }
                                    plan = result
                                    planCreatedAt = System.currentTimeMillis()
                                    hintView?.updatePlan(if (hintsEnabled) result else null)
                                    if (hintsEnabled) setStatus(result.summary)
                                    if (autoMode && targetIsForeground && !autoRunning && result.moves.isNotEmpty()) {
                                        mainHandler.postDelayed({ runAuto() }, 250L)
                                    } else if (autoMode && targetIsForeground && result.moves.isEmpty()) {
                                        setStatus("กำลังรอชิ้นส่วนชุดใหม่ • อ่านกระดานต่ออัตโนมัติ")
                                    }
                                }
                            }
                        }
                    }
                } catch (error: Exception) {
                    if (!serviceDestroyed) {
                        mainHandler.post {
                            if (!serviceDestroyed && (targetIsForeground || !isRealtime)) {
                                plan = null
                                hintView?.updatePlan(null)
                                setStatus("อ่านกระดานไม่ได้: " + (error.message ?: "ลองเปิดหน้ากระดานใหม่"))
                            }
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

"""
o = o[:start] + new_scan_tail + o[end:]

o = once(o,
"""        fun updatePlan(value: GameSolver.Plan?) {
            currentPlan = value
            visibility = if (value != null && hintsEnabled && targetIsForeground) View.VISIBLE else View.GONE
            invalidate()
        }
""",
"""        fun updatePlan(value: GameSolver.Plan?) {
            val old = currentPlan
            val unchanged = old?.stateSignature == value?.stateSignature &&
                old?.moves?.firstOrNull() == value?.moves?.firstOrNull() &&
                old?.trayPieces?.map { it.index to it.cells } == value?.trayPieces?.map { it.index to it.cells }
            currentPlan = value
            val shouldShow = value != null && hintsEnabled && targetIsForeground
            val desiredVisibility = if (shouldShow) View.VISIBLE else View.GONE
            if (visibility != desiredVisibility) visibility = desiredVisibility
            if (!unchanged) invalidate()
        }
""", "avoid blink on identical plan")

o = once(o,
"""            canvas.restore()
            canvas.restore()
            postInvalidateDelayed(100L)
""",
"""            canvas.restore()
            // Number each real tray piece at its detected anchor tile.
            val trayBadgePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xE817243A.toInt() }
            val trayBadgeRadius = cell * 0.11f
            labelPaint.textSize = cell * 0.15f
            for (piece in active.trayPieces) {
                // Keep the badge just outside the detected tile so it does not cover
                // the bright face that the tray recognizer samples.
                val badgeX = piece.sourceAnchorX - cell * 0.34f
                val badgeY = piece.sourceAnchorY - cell * 0.34f
                canvas.drawCircle(badgeX, badgeY, trayBadgeRadius, trayBadgePaint)
                canvas.drawText("${piece.index + 1}", badgeX, badgeY + cell * 0.055f, labelPaint)
            }
            canvas.restore()
            postInvalidateDelayed(70L)
""", "draw numbers on all three tray pieces")
overlay.write_text(o)

access = root / "AutoAccessibilityService.kt"
a = access.read_text()
start = a.index("        val path = Path().apply {")
end = a.index("        val accepted = dispatchGesture", start)
new_path = """        val dx = move.targetX - move.sourceX
        val dy = move.targetY - move.sourceY
        // Straight centre-to-centre drag, with a small early-release compensation.
        val endX = move.sourceX + dx * 0.985f
        val endY = move.sourceY + dy * 0.985f
        val path = Path().apply {
            moveTo(move.sourceX, move.sourceY)
            lineTo(endX, endY)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 700))
            .build()
"""
a = a[:start] + new_path + a[end:]
a = once(a,
"""                mainHandler.postDelayed({ runMoveAt(moves, index + 1, onFinished) }, 900)
""",
"""                mainHandler.postDelayed({ runMoveAt(moves, index + 1, onFinished) }, 750)
""", "settle after straighter drag")
access.write_text(a)

gradle = repo_root / "BlockBlastHelper/app/build.gradle.kts"
g = gradle.read_text()
if 'versionName = "0.9.0"' not in g:
    raise SystemExit("Expected v0.9.0 base version")
g = g.replace("versionCode = 9", "versionCode = 10").replace('versionName = "0.9.0"', 'versionName = "1.0.0"')
gradle.write_text(g)

print("Applied v1.0.0 stable guide, numbered tray pieces and refined AUTO path.")
