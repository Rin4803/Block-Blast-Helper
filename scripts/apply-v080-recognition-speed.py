from pathlib import Path

repo_root = Path(__file__).resolve().parent
if repo_root.name == "scripts":
    repo_root = repo_root.parent
root = repo_root / "BlockBlastHelper/app/src/main/java/com/example/blockblasthelper"
D = chr(36)

def replace_once(src, old, new, label):
    if label == "replace green-only tile test with connected components":
        start = src.index("    private fun isBoardTile(")
        end = src.index("    private fun averageLuma(", start)
        return src[:start] + new + src[end:]
    count = src.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return src.replace(old, new, 1)

solver = root / "GameSolver.kt"
s = solver.read_text()
s = replace_once(
    s,
    """    data class Piece(val index: Int, val cells: List<Cell>, val sourceLeftX: Float, val sourceTopY: Float) {
        val height: Int get() = (cells.maxOfOrNull { it.r } ?: 0) + 1
        val width: Int get() = (cells.maxOfOrNull { it.c } ?: 0) + 1
    }
""",
    """    data class Piece(val index: Int, val cells: List<Cell>, val sourceAnchorX: Float, val sourceAnchorY: Float) {
        val height: Int get() = (cells.maxOfOrNull { it.r } ?: 0) + 1
        val width: Int get() = (cells.maxOfOrNull { it.c } ?: 0) + 1
    }
    private data class TileBlob(val centerX: Float, val centerY: Float, val width: Int, val height: Int, val area: Int)
""",
    "piece source anchor model"
)

s = replace_once(
    s,
    """        val board = Array(8) { r -> BooleanArray(8) { c ->
            isBoardTile(bitmap, boardLeft + (c + 0.5f) * cellSize, boardTop + (r + 0.5f) * cellSize, cellSize)
        } }
""",
    """        val board = Array(8) { r -> BooleanArray(8) { c ->
            averageLuma(bitmap, boardLeft + (c + 0.5f) * cellSize, boardTop + (r + 0.5f) * cellSize, cellSize * 0.30f) > 115f
        } }
""",
    "theme independent board occupancy"
)

start = s.index("        val mini = cellSize * 0.44f")
end = s.index("        val stateSignature = buildString", start)
s = s[:start] + "        val pieces = detectTrayPieces(bitmap, cellSize)\n\n" + s[end:]

s = replace_once(
    s,
    '        val scanDiagnostic = "อ่านกระดาน $occupiedCells/64 ช่อง • พบชิ้นส่วน ' + D + '{pieces.size}/3"',
    '        val pieceCounts = pieces.sortedBy { it.index }.joinToString(" • ") { "ชิ้น ' + D + '{it.index + 1}: ' + D + '{it.cells.size} ช่อง" }\n' +
    '        val scanDiagnostic = "อ่านกระดาน $occupiedCells/64 ช่อง • ' + D + '{pieces.size}/3 ชิ้น" +\n' +
    '            if (pieceCounts.isNotBlank()) " • $pieceCounts" else ""',
    "show exact tile count per piece"
)

s = replace_once(
    s,
    """        initialBoard: Array<BooleanArray>, pieces: List<Piece>,
        boardLeft: Float, boardTop: Float, cellSize: Float, mini: Float
""",
    """        initialBoard: Array<BooleanArray>, pieces: List<Piece>,
        boardLeft: Float, boardTop: Float, cellSize: Float
""",
    "remove assumed tray pitch from search"
)

s = replace_once(
    s,
    "val states = search(board, pieces, boardLeft, boardTop, cellSize, mini)",
    "val states = search(board, pieces, boardLeft, boardTop, cellSize)",
    "remove obsolete mini argument"
)

s = replace_once(
    s,
    """                    // sourceLeftX/sourceTopY are already the sampled CENTER of the first occupied tray tile.
                    // Add whole tile pitches only; a half-tile offset starts the gesture between blocks.
                    val sourceX = piece.sourceLeftX + anchor.c * mini
                    val sourceY = piece.sourceTopY + anchor.r * mini
""",
    """                    // Use the exact detected center of the first occupied tray tile.
                    // No inferred half-cell or accumulated pitch offset.
                    val sourceX = piece.sourceAnchorX
                    val sourceY = piece.sourceAnchorY
""",
    "use detected piece anchor for drag"
)

s = replace_once(
    s,
    """    private fun isBoardTile(bitmap: Bitmap, cx: Float, cy: Float, unit: Float): Boolean {
        val (red, green, blue) = averageRgb(bitmap, cx, cy, unit * 0.30f)
        return green > 145f && green > red * 1.12f && green > blue * 1.04f && (green - red) > 24f
    }

    private fun isPieceTile(bitmap: Bitmap, cx: Float, cy: Float, unit: Float): Boolean {
        val (red, green, blue) = averageRgb(bitmap, cx, cy, unit * 0.40f)
        return green > 145f && green > red * 1.16f && blue > 15f &&
            (green - red) > 24f && (green - blue) > 15f
    }
""",
    """    private fun detectTrayPieces(bitmap: Bitmap, boardCellSize: Float): List<Piece> {
        val imageWidth = bitmap.width
        val imageHeight = bitmap.height
        val x0 = (imageWidth * 0.06f).toInt().coerceIn(0, imageWidth - 1)
        val x1 = (imageWidth * 0.94f).toInt().coerceIn(x0 + 1, imageWidth)
        val y0 = (imageHeight * 0.68f).toInt().coerceIn(0, imageHeight - 1)
        val y1 = (imageHeight * 0.83f).toInt().coerceIn(y0 + 1, imageHeight)
        val regionWidth = x1 - x0
        val regionHeight = y1 - y0
        val mask = ByteArray(regionWidth * regionHeight)

        // Bright square faces are shared by the green and gold tile themes.
        var offset = 0
        for (y in y0 until y1) {
            for (x in x0 until x1) {
                val color = bitmap.getPixel(x, y)
                val red = (color shr 16) and 0xFF
                val green = (color shr 8) and 0xFF
                val blue = color and 0xFF
                val luma = (299 * red + 587 * green + 114 * blue) / 1000
                if (luma >= 128) mask[offset] = 1
                offset++
            }
        }

        val minSide = boardCellSize * 0.32f
        val maxSide = boardCellSize * 0.53f
        val minArea = boardCellSize * boardCellSize * 0.10f
        val maxArea = boardCellSize * boardCellSize * 0.32f
        val queue = IntArray(mask.size)
        val blobs = mutableListOf<TileBlob>()

        for (start in mask.indices) {
            if (mask[start].toInt() != 1) continue
            var head = 0
            var tail = 0
            queue[tail++] = start
            mask[start] = 2
            var minX = regionWidth
            var maxX = -1
            var minY = regionHeight
            var maxY = -1
            var area = 0

            while (head < tail) {
                val current = queue[head++]
                val px = current % regionWidth
                val py = current / regionWidth
                area++
                if (px < minX) minX = px
                if (px > maxX) maxX = px
                if (py < minY) minY = py
                if (py > maxY) maxY = py

                for (dy in -1..1) for (dx in -1..1) {
                    if (dx == 0 && dy == 0) continue
                    val nx = px + dx
                    val ny = py + dy
                    if (nx !in 0 until regionWidth || ny !in 0 until regionHeight) continue
                    val next = ny * regionWidth + nx
                    if (mask[next].toInt() == 1) {
                        mask[next] = 2
                        queue[tail++] = next
                    }
                }
            }

            val boxWidth = maxX - minX + 1
            val boxHeight = maxY - minY + 1
            val aspect = boxWidth.toFloat() / boxHeight.coerceAtLeast(1)
            if (boxWidth < minSide || boxWidth > maxSide ||
                boxHeight < minSide || boxHeight > maxSide ||
                aspect !in 0.78f..1.22f ||
                area < minArea || area > maxArea
            ) continue

            blobs.add(
                TileBlob(
                    x0 + (minX + maxX) / 2f,
                    y0 + (minY + maxY) / 2f,
                    boxWidth,
                    boxHeight,
                    area
                )
            )
        }

        val slotAnchors = floatArrayOf(imageWidth * 0.208f, imageWidth * 0.500f, imageWidth * 0.792f)
        val grouped = Array(3) { mutableListOf<TileBlob>() }
        for (blob in blobs) {
            val slot = (0..2).minByOrNull { kotlin.math.abs(blob.centerX - slotAnchors[it]) } ?: continue
            if (kotlin.math.abs(blob.centerX - slotAnchors[slot]) <= boardCellSize * 0.70f) {
                grouped[slot].add(blob)
            }
        }

        val pitch = boardCellSize * 0.455f
        val result = mutableListOf<Piece>()
        for (index in 0..2) {
            val group = grouped[index]
            if (group.isEmpty()) continue
            val minCenterX = group.minOf { it.centerX }
            val minCenterY = group.minOf { it.centerY }
            val byCell = linkedMapOf<Cell, TileBlob>()
            var invalid = false

            for (blob in group) {
                val col = kotlin.math.round((blob.centerX - minCenterX) / pitch).toInt()
                val row = kotlin.math.round((blob.centerY - minCenterY) / pitch).toInt()
                val expectedX = minCenterX + col * pitch
                val expectedY = minCenterY + row * pitch
                if (kotlin.math.abs(blob.centerX - expectedX) > pitch * 0.30f ||
                    kotlin.math.abs(blob.centerY - expectedY) > pitch * 0.30f ||
                    row !in 0..2 || col !in 0..2
                ) {
                    invalid = true
                    break
                }
                if (byCell.put(Cell(row, col), blob) != null) {
                    invalid = true
                    break
                }
            }
            if (invalid || byCell.isEmpty()) continue

            val rawCells = byCell.keys.toList()
            if (!isConnected(rawCells)) continue
            val minRow = rawCells.minOf { it.r }
            val minCol = rawCells.minOf { it.c }
            val normalized = rawCells.map { Cell(it.r - minRow, it.c - minCol) }
            val anchor = normalized.minWithOrNull(compareBy<Cell> { it.r }.thenBy { it.c }) ?: continue
            val rawAnchor = Cell(anchor.r + minRow, anchor.c + minCol)
            val anchorBlob = byCell[rawAnchor] ?: continue
            result.add(Piece(index, normalized, anchorBlob.centerX, anchorBlob.centerY))
        }
        return result
    }
""",
    "replace green-only tile test with connected components"
)

s = replace_once(
    s,
    """    private fun averageLuma(bitmap: Bitmap, cx: Float, cy: Float, patch: Float): Float {
        val (r, g, b) = averageRgb(bitmap, cx, cy, patch)
        return 0.299f * r + 0.587f * g + 0.114f * b
    }

    private fun averageRgb(bitmap: Bitmap, cx: Float, cy: Float, patch: Float): Triple<Float, Float, Float> {
        val half = max(2, (patch / 2f).toInt())
        val x0 = (cx.toInt() - half).coerceIn(0, bitmap.width - 1)
        val x1 = (cx.toInt() + half).coerceIn(0, bitmap.width - 1)
        val y0 = (cy.toInt() - half).coerceIn(0, bitmap.height - 1)
        val y1 = (cy.toInt() + half).coerceIn(0, bitmap.height - 1)
        var r = 0L; var g = 0L; var b = 0L; var count = 0L
        var y = y0
        while (y <= y1) {
            var x = x0
            while (x <= x1) {
                val color = bitmap.getPixel(x, y)
                r += (color shr 16) and 0xFF
                g += (color shr 8) and 0xFF
                b += color and 0xFF
                count++
                x += 2
            }
            y += 2
        }
        if (count == 0L) return Triple(0f, 0f, 0f)
        return Triple(r.toFloat() / count, g.toFloat() / count, b.toFloat() / count)
    }
""",
    """    private fun averageLuma(bitmap: Bitmap, cx: Float, cy: Float, patch: Float): Float {
        val half = max(2, (patch / 2f).toInt())
        val x0 = (cx.toInt() - half).coerceIn(0, bitmap.width - 1)
        val x1 = (cx.toInt() + half).coerceIn(0, bitmap.width - 1)
        val y0 = (cy.toInt() - half).coerceIn(0, bitmap.height - 1)
        val y1 = (cy.toInt() + half).coerceIn(0, bitmap.height - 1)
        var total = 0L
        var count = 0L
        var y = y0
        while (y <= y1) {
            var x = x0
            while (x <= x1) {
                val color = bitmap.getPixel(x, y)
                val red = (color shr 16) and 0xFF
                val green = (color shr 8) and 0xFF
                val blue = color and 0xFF
                total += (299 * red + 587 * green + 114 * blue) / 1000
                count++
                x += 2
            }
            y += 2
        }
        return if (count == 0L) 0f else total.toFloat() / count
    }
""",
    "simplify luma sampling"
)
solver.write_text(s)

capture = root / "CaptureService.kt"
c = capture.read_text()
c = replace_once(
    c,
    """        fun getLatestFrame(): Bitmap? = synchronized(bitmapLock) {
            latestBitmap?.copy(Bitmap.Config.ARGB_8888, false)
        }

        fun frameAgeMs(): Long {
""",
    """        fun getLatestFrame(): Bitmap? = synchronized(bitmapLock) {
            latestBitmap?.copy(Bitmap.Config.ARGB_8888, false)
        }

        fun latestFrameAtMs(): Long = synchronized(bitmapLock) { lastFrameAtMs }

        fun getLatestFrameAfter(timestampMs: Long): Bitmap? = synchronized(bitmapLock) {
            if (lastFrameAtMs <= timestampMs) null else latestBitmap?.copy(Bitmap.Config.ARGB_8888, false)
        }

        fun frameAgeMs(): Long {
""",
    "add fresh-frame accessors"
)
c = replace_once(c, "if (now - lastBitmapBuildAtMs < 450L)", "if (now - lastBitmapBuildAtMs < 350L)", "raise capture frame rate")
capture.write_text(c)

overlay = root / "OverlayService.kt"
o = overlay.read_text()
o = replace_once(o, "mainHandler.postDelayed(this, 1_500L)", "mainHandler.postDelayed(this, 350L)", "faster foreground loop")
o = replace_once(o, "System.currentTimeMillis() - lastScanRequestAt >= 1_200L", "System.currentTimeMillis() - lastScanRequestAt >= 450L", "faster scan cadence")

start = o.index("    private fun scanBoard(isRealtime: Boolean) {")
end = o.index("    private fun runAuto() {", start)
scan = """    private fun scanBoard(isRealtime: Boolean) {
        if (serviceDestroyed || autoRunning || !analyzing.compareAndSet(false, true)) return
        lastScanRequestAt = System.currentTimeMillis()

        if (!CaptureService.isCapturing || CaptureService.frameAgeMs() > 2_500L) {
            analyzing.set(false)
            if (!isRealtime) setStatus("ยังไม่มีภาพสด • กลับไปเริ่มจับภาพหน้าจอในแอป Helper")
            return
        }

        val wasHintVisible = hintView?.visibility == View.VISIBLE
        if (wasHintVisible) hintView?.visibility = View.GONE
        val frameMarker = if (wasHintVisible) CaptureService.latestFrameAtMs() else 0L
        if (!isRealtime) setStatus("กำลังอ่านกระดานและชิ้นส่วน...")

        fun submitFrame(bitmap: android.graphics.Bitmap) {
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

        val timeoutAt = SystemClock.elapsedRealtime() + 900L
        val framePoll = object : Runnable {
            override fun run() {
                pendingScanTask = null
                if (serviceDestroyed) {
                    analyzing.set(false)
                    return
                }
                val bitmap = if (wasHintVisible) CaptureService.getLatestFrameAfter(frameMarker)
                             else CaptureService.getLatestFrame()
                if (bitmap == null && wasHintVisible && SystemClock.elapsedRealtime() < timeoutAt) {
                    pendingScanTask = this
                    mainHandler.postDelayed(this, 25L)
                    return
                }

                if (wasHintVisible && hintsEnabled && targetIsForeground && !serviceDestroyed) {
                    hintView?.visibility = View.VISIBLE
                }
                if (bitmap == null) {
                    analyzing.set(false)
                    if (!isRealtime) setStatus("ยังไม่ได้ภาพใหม่หลังซ่อนคำแนะนำ • กำลังลองอีกครั้ง")
                    return
                }
                submitFrame(bitmap)
            }
        }
        pendingScanTask = framePoll
        mainHandler.postDelayed(framePoll, if (wasHintVisible) 25L else 0L)
    }

"""
o = o[:start] + scan + o[end:]
overlay.write_text(o)

gradle = repo_root / "BlockBlastHelper/app/build.gradle.kts"
g = gradle.read_text()
if 'versionName = "0.7.0"' not in g:
    raise SystemExit("Expected v0.7.0 before increment")
g = g.replace("versionCode = 7", "versionCode = 8").replace('versionName = "0.7.0"', 'versionName = "0.8.0"')
gradle.write_text(g)

print("Applied v0.8.0 component-based tray detection and faster fresh-frame scanning.")
