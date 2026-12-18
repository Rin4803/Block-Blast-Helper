from pathlib import Path

repo_root = Path(__file__).resolve().parent
if repo_root.name == "scripts":
    repo_root = repo_root.parent
root = repo_root / "BlockBlastHelper/app/src/main/java/com/example/blockblasthelper"
solver = root / "GameSolver.kt"
s = solver.read_text()

def once(src, old, new, label):
    count = src.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return src.replace(old, new, 1)

s = once(s,
"""        val boardLeft = w * 0.053f
        val boardTop = h * 0.240f
        val boardSize = w * 0.894f
""",
"""        // Tile-grid bounds inside the outer frame, calibrated against the supplied live capture.
        val boardLeft = w * 0.058f
        val boardTop = h * 0.243f
        val boardSize = w * 0.883f
""", "board calibration")

s = once(s,
    "val trayCenters = floatArrayOf(w * 0.208f, w * 0.500f, w * 0.768f)",
    "val trayCenters = floatArrayOf(w * 0.208f, w * 0.500f, w * 0.792f)",
    "third tray center")

s = once(s,
"""                    // sourceLeftX/sourceTopY are the top-left edge of the first occupied tile.
                    // Use its CENTER so the finger-to-piece offset matches the target cell center.
                    val sourceX = piece.sourceLeftX + (anchor.c + 0.5f) * mini
                    val sourceY = piece.sourceTopY + (anchor.r + 0.5f) * mini
""",
"""                    // sourceLeftX/sourceTopY are already the sampled CENTER of the first occupied tray tile.
                    // Add whole tile pitches only; a half-tile offset starts the gesture between blocks.
                    val sourceX = piece.sourceLeftX + anchor.c * mini
                    val sourceY = piece.sourceTopY + anchor.r * mini
""", "drag anchor center")
solver.write_text(s)

overlay = root / "OverlayService.kt"
s = overlay.read_text()

old = """        val bitmap = CaptureService.getLatestFrame()
        if (bitmap == null) {
            analyzing.set(false)
            if (!isRealtime) setStatus("ยังไม่ได้รับภาพจาก Android")
            return
        }
        if (!isRealtime) setStatus("กำลังอ่านกระดานและชิ้นส่วน...")
        analyzer.execute {
            try {
                val result = GameSolver.solve(bitmap)
                mainHandler.post {
"""
new = """        val wasHintVisible = hintView?.visibility == View.VISIBLE
        if (wasHintVisible) hintView?.visibility = View.GONE
        if (!isRealtime) setStatus("กำลังอ่านกระดานและชิ้นส่วน...")
        // Let MediaProjection deliver a clean frame without the helper's own rainbow outlines.
        mainHandler.postDelayed({
            val bitmap = CaptureService.getLatestFrame()
            if (wasHintVisible && hintsEnabled && targetIsForeground) {
                hintView?.visibility = View.VISIBLE
            }
            if (bitmap == null) {
                analyzing.set(false)
                if (!isRealtime) setStatus("ยังไม่ได้รับภาพจาก Android")
                return@postDelayed
            }
            analyzer.execute {
                try {
                    val result = GameSolver.solve(bitmap)
                    mainHandler.post {
"""
s = once(s, old, new, "clean-frame scan start")

old_end = """                    }
                }
            } catch (e: Exception) {
                mainHandler.post {
                    if (targetIsForeground || !isRealtime) {
                        plan = null
                        hintView?.updatePlan(null)
                        setStatus("อ่านกระดานไม่ได้: ${e.message ?: "ไม่พบกระดาน/ชิ้นส่วน"}")
                    }
                }
            } finally {
                bitmap.recycle()
                analyzing.set(false)
            }
        }
    }
"""
new_end = """                    }
                }
                } catch (e: Exception) {
                    mainHandler.post {
                        if (targetIsForeground || !isRealtime) {
                            plan = null
                            hintView?.updatePlan(null)
                            setStatus("อ่านกระดานไม่ได้: ${e.message ?: "ไม่พบกระดาน/ชิ้นส่วน"}")
                        }
                    }
                } finally {
                    bitmap.recycle()
                    analyzing.set(false)
                }
            }
        }, 120L)
    }
"""
s = once(s, old_end, new_end, "clean-frame scan end")

s = once(s,
"""                val matrix = Matrix().apply { setRotate(phase + index * 65f, centerX, centerY) }
""",
"""                val matrix = Matrix().apply { setRotate(phase + index * 120f, centerX, centerY) }
""", "separate piece rainbow phases")

old_draw = """                for (cellPos in cells) {
                    // Keep the center of each tile untouched: the screen reader samples there.
                    // The guide is an outline only, so it cannot be mistaken for a filled block.
                    val left = active.boardLeft + (move.col + cellPos.c) * cell + cell * 0.08f
                    val top = active.boardTop + (move.row + cellPos.r) * cell + cell * 0.08f
                    val rect = RectF(left, top, left + cell * 0.84f, top + cell * 0.84f)
                    val radius = cell * 0.14f
                    canvas.drawRoundRect(rect, radius, radius, glowPaint)
                    canvas.drawRoundRect(rect, radius, radius, edgePaint)
                }
"""
new_draw = """                for (cellPos in cells) {
                    // Outline only; keep the tile center clear for recognition.
                    val left = active.boardLeft + (move.col + cellPos.c) * cell + cell * 0.075f
                    val top = active.boardTop + (move.row + cellPos.r) * cell + cell * 0.075f
                    val rect = RectF(left, top, left + cell * 0.85f, top + cell * 0.85f)
                    val radius = cell * 0.14f
                    canvas.drawRoundRect(rect, radius, radius, glowPaint)
                    canvas.drawRoundRect(rect, radius, radius, edgePaint)
                }
                // Number each distinct placement near the outside corner of its first tile.
                // Adjacent pieces can no longer read visually as one large rectangle.
                val first = cells.minWithOrNull(compareBy<GameSolver.Cell> { it.r }.thenBy { it.c })!!
                val badgeX = active.boardLeft + (move.col + first.c) * cell + cell * 0.19f
                val badgeY = active.boardTop + (move.row + first.r) * cell + cell * 0.19f
                val badgeRadius = cell * 0.145f
                val badgePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xE817243A.toInt() }
                canvas.drawCircle(badgeX, badgeY, badgeRadius, badgePaint)
                labelPaint.textSize = cell * 0.19f
                canvas.drawText("${index + 1}", badgeX, badgeY + cell * 0.065f, labelPaint)
"""
s = once(s, old_draw, new_draw, "numbered piece guides")

old = """            val phase = (SystemClock.uptimeMillis() % 5_000L) / 5_000f * 360f
            val cell = active.cellSize
            for ((index, move) in active.moves.withIndex()) {
"""
new = """            val phase = (SystemClock.uptimeMillis() % 5_000L) / 5_000f * 360f
            val cell = active.cellSize
            // The floating window may start below the system status-bar inset, while
            // MediaProjection coordinates start at the physical screen's top edge.
            val insetId = resources.getIdentifier("status_bar_height", "dimen", "android")
            val fallbackInset = if (insetId != 0) resources.getDimensionPixelSize(insetId) else 0
            val reportedInset = if (android.os.Build.VERSION.SDK_INT >= 30) {
                rootWindowInsets?.getInsets(android.view.WindowInsets.Type.statusBars())?.top ?: 0
            } else {
                @Suppress("DEPRECATION")
                rootWindowInsets?.systemWindowInsetTop ?: 0
            }
            val topInset = if (reportedInset > 0) reportedInset else fallbackInset
            canvas.save()
            canvas.translate(0f, -topInset.toFloat())
            for ((index, move) in active.moves.withIndex()) {
"""
s = once(s, old, new, "overlay coordinate origin")
s = once(s,
"""            postInvalidateDelayed(40L)
""",
"""            canvas.restore()
            postInvalidateDelayed(40L)
""", "restore canvas transform")
overlay.write_text(s)

access = root / "AutoAccessibilityService.kt"
a = access.read_text()
a = once(a,
"""            cubicTo(
                move.sourceX + dx * 0.08f, move.sourceY + dy * 0.08f,
                move.targetX - dx * 0.08f, move.targetY - dy * 0.08f,
                move.targetX, move.targetY
            )
""",
"""            // Ease into movement but finish exactly at the target cell center.
            cubicTo(
                move.sourceX + dx * 0.18f, move.sourceY + dy * 0.18f,
                move.targetX - dx * 0.12f, move.targetY - dy * 0.12f,
                move.targetX, move.targetY
            )
""", "controlled drag curve")
a = once(a,
"""            .addStroke(GestureDescription.StrokeDescription(path, 0, 900))
""",
"""            .addStroke(GestureDescription.StrokeDescription(path, 0, 1_050))
""", "slower controlled drag")
access.write_text(a)

build = repo_root / "BlockBlastHelper/app/build.gradle.kts"
b = build.read_text().replace("versionCode = 4", "versionCode = 5").replace('versionName = "0.4.0"', 'versionName = "0.5.0"')
build.write_text(b)

print("Applied v0.5.0 calibrated reader, numbered rainbow guides and corrected auto-drag.")
