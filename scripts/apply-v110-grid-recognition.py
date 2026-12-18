from pathlib import Path

repo_root = Path(__file__).resolve().parent
if repo_root.name == "scripts":
    repo_root = repo_root.parent
root = repo_root / "BlockBlastHelper/app/src/main/java/com/example/blockblasthelper"

def replace_once(src, old, new, label):
    count = src.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return src.replace(old, new, 1)

solver = root / "GameSolver.kt"
s = solver.read_text()

# Dark blue/red tiles in the supplied screenshots average luma ~90-100,
# while empty board cells are ~37. The old 115 threshold classified them as empty.
s = replace_once(
    s,
    "averageLuma(bitmap, boardLeft + (c + 0.5f) * cellSize, boardTop + (r + 0.5f) * cellSize, cellSize * 0.30f) > 115f",
    "averageLuma(bitmap, boardLeft + (c + 0.5f) * cellSize, boardTop + (r + 0.5f) * cellSize, cellSize * 0.30f) > 65f",
    "lower board occupancy threshold for dark colored tiles"
)

# Replace the connected-component tray detector. Touching tile faces merge into one
# component, and its 3x3 limit rejected 4/5-tile lines. Sample tile centres on a
# 5x5 lattice, with half-pitch phases to support even-width/even-height shapes.
start = s.index("    private fun detectTrayPieces(")
end = s.index("    private fun averageLuma(", start)
detector = """    private fun detectTrayPieces(bitmap: Bitmap, boardCellSize: Float): List<Piece> {
        val pitch = boardCellSize * 0.455f
        val trayCenterY = bitmap.height * 0.76f
        val slotCenters = floatArrayOf(
            bitmap.width * 0.208f,
            bitmap.width * 0.500f,
            bitmap.width * 0.792f
        )
        val threshold = 165f
        val result = mutableListOf<Piece>()

        for (slot in 0..2) {
            var bestCells: List<Cell> = emptyList()
            var bestAnchorX = 0f
            var bestAnchorY = 0f
            var bestCount = -1
            var bestStrength = -1f

            // Odd dimensions are centred on a tile; even dimensions are centred
            // between two tiles. Test both lattice phases on both axes.
            for (phaseX in floatArrayOf(0f, pitch * 0.5f)) {
                for (phaseY in floatArrayOf(0f, pitch * 0.5f)) {
                    val found = mutableListOf<Pair<Cell, Float>>()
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
                }
            }

            if (bestCells.isEmpty() || bestCells.size > 25 || !isConnected(bestCells)) continue

            val minRow = bestCells.minOf { it.r }
            val minCol = bestCells.minOf { it.c }
            val normalized = bestCells
                .map { Cell(it.r - minRow, it.c - minCol) }
                .sortedWith(compareBy<Cell> { it.r }.thenBy { it.c })

            result.add(Piece(slot, normalized, bestAnchorX, bestAnchorY))
        }

        return result
    }

    private fun sampleTrayPeak(bitmap: Bitmap, cx: Float, cy: Float, patch: Float): Float {
        val half = max(2, (patch / 2f).toInt())
        val x0 = (cx.toInt() - half).coerceIn(0, bitmap.width - 1)
        val x1 = (cx.toInt() + half).coerceIn(0, bitmap.width - 1)
        val y0 = (cy.toInt() - half).coerceIn(0, bitmap.height - 1)
        val y1 = (cy.toInt() + half).coerceIn(0, bitmap.height - 1)

        var red = 0L
        var green = 0L
        var blue = 0L
        var count = 0L
        var y = y0
        while (y <= y1) {
            var x = x0
            while (x <= x1) {
                val color = bitmap.getPixel(x, y)
                red += (color shr 16) and 0xFF
                green += (color shr 8) and 0xFF
                blue += color and 0xFF
                count++
                x += 2
            }
            y += 2
        }
        if (count == 0L) return 0f
        return maxOf(
            red.toFloat() / count,
            green.toFloat() / count,
            blue.toFloat() / count
        )
    }

"""
s = s[:start] + detector + s[end:]
solver.write_text(s)

# Use the exact target cell centre; the old 98.5% release stopped short of the target.
access = root / "AutoAccessibilityService.kt"
a = access.read_text()
start = a.index("        val dx = move.targetX - move.sourceX")
end = a.index("        val accepted = dispatchGesture", start)
gesture = """        // Drag in a straight line and release at the exact centre of the target
        // anchor cell. Do not apply a percentage offset: even a small offset can
        // snap the piece into an adjacent cell on a tight board.
        val path = Path().apply {
            moveTo(move.sourceX, move.sourceY)
            lineTo(move.targetX, move.targetY)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 900))
            .build()
"""
a = a[:start] + gesture + a[end:]
a = replace_once(
    a,
    "mainHandler.postDelayed({ runMoveAt(moves, index + 1, onFinished) }, 750)",
    "mainHandler.postDelayed({ runMoveAt(moves, index + 1, onFinished) }, 600)",
    "shorten post-drop settle"
)
access.write_text(a)

# Slower continuous rainbow sweep reduces the appearance of flicker.
overlay = root / "OverlayService.kt"
o = overlay.read_text()
o = replace_once(
    o,
    "val phase = (SystemClock.uptimeMillis() % 5_000L) / 5_000f * 360f",
    "val phase = (SystemClock.uptimeMillis() % 9_000L) / 9_000f * 360f",
    "slow rainbow sweep"
)
o = replace_once(
    o,
    "postInvalidateDelayed(70L)",
    "postInvalidateDelayed(110L)",
    "reduce overlay redraw frequency"
)
# Ensure updatePlan compares tray anchor coordinates too, while retaining stable states.
o = replace_once(
    o,
    "old?.trayPieces?.map { it.index to it.cells } == value?.trayPieces?.map { it.index to it.cells }",
    "old?.trayPieces?.map { Triple(it.index, it.cells, it.sourceAnchorX to it.sourceAnchorY) } == value?.trayPieces?.map { Triple(it.index, it.cells, it.sourceAnchorX to it.sourceAnchorY) }",
    "compare stable tray positions"
)
overlay.write_text(o)

gradle = repo_root / "BlockBlastHelper/app/build.gradle.kts"
g = gradle.read_text()
if 'versionName = "1.0.0"' not in g:
    raise SystemExit("Expected base version 1.0.0")
g = g.replace("versionCode = 10", "versionCode = 11").replace('versionName = "1.0.0"', 'versionName = "1.1.0"')
gradle.write_text(g)

print("Applied v1.1.0 dark-tile board recognition, 5x5 tray lattice, and exact AUTO target release.")
