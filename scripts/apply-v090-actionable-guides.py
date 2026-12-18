from pathlib import Path

repo_root = Path(__file__).resolve().parent
if repo_root.name == "scripts":
    repo_root = repo_root.parent
root = repo_root / "BlockBlastHelper/app/src/main/java/com/example/blockblasthelper"

solver = root / "GameSolver.kt"
s = solver.read_text()
start = s.index("        val lines = best.moves.mapIndexed")
end = s.index("\n    }\n\n    private fun search(", start)

replacement = """        // Only the first move is actionable on the current board. Later moves in
        // best.moves are simulated after earlier placements and line clears, so their
        // coordinates must not be shown until the board has actually changed.
        val firstMove = best.moves.first()
        val firstPiece = pieces.first { it.index == firstMove.pieceIndex }
        val width = firstPiece.width
        val height = firstPiece.height
        val targetCells = firstMove.cells
            .sortedWith(compareBy<Cell> { it.r }.thenBy { it.c })
            .joinToString(" → ") {
                "แถว ${firstMove.row + it.r + 1}, คอลัมน์ ${firstMove.col + it.c + 1}"
            }
        val firstLine = "วางตอนนี้: ชิ้น ${firstMove.pieceIndex + 1} (${width}×${height}, ${firstPiece.cells.size} ช่อง)"
        val dimensions = pieces.sortedBy { it.index }.joinToString(" • ") {
            "ชิ้น ${it.index + 1}: ${it.width}×${it.height}/${it.cells.size}"
        }
        val clearText = if (best.clears > 0) "\\\\nหลังวางตามลำดับจำลอง อาจเคลียร์รวม ${best.clears} แถว/คอลัมน์" else ""
        val summary = firstLine + "\\\\nตำแหน่ง: " + targetCells +
            "\\\\nรูปทรง: " + dimensions +
            "\\\\nวางชิ้นนี้ก่อน แล้วระบบจะอ่านกระดานใหม่เพื่อบอกชิ้นถัดไป" + clearText
        return Plan(best.moves, summary, boardLeft, boardTop, cellSize, stateSignature)"""
s = s[:start] + replacement + s[end:]
solver.write_text(s)

overlay = root / "OverlayService.kt"
o = overlay.read_text()
old = """            // Full-screen WindowManager view: draw directly in screen-sized local coordinates.
            for ((index, move) in active.moves.withIndex()) {
"""
new = """            // WindowManager can place this overlay below the status bar even with
            // FLAG_LAYOUT_IN_SCREEN. Convert physical MediaProjection coordinates
            // into the actual local origin of this View on every draw.
            val screenOrigin = IntArray(2)
            getLocationOnScreen(screenOrigin)
            canvas.save()
            canvas.translate(-screenOrigin[0].toFloat(), -screenOrigin[1].toFloat())

            // Only show the first actionable placement. Future moves are based on
            // simulated line clears and must wait for a fresh board scan.
            canvas.save()
            canvas.clipRect(
                active.boardLeft,
                active.boardTop,
                active.boardLeft + cell * 8f,
                active.boardTop + cell * 8f
            )
            for ((index, move) in active.moves.take(1).withIndex()) {
"""
if o.count(old) != 1:
    raise SystemExit(f"overlay draw loop anchor expected 1, found {o.count(old)}")
o = o.replace(old, new, 1)

old_label = """                canvas.drawText("${index + 1}", badgeX, badgeY + cell * 0.065f, labelPaint)
            }
            postInvalidateDelayed(100L)
"""
new_label = """                // Badge identifies which bottom tray piece to pick, not move order.
                canvas.drawText("${move.pieceIndex + 1}", badgeX, badgeY + cell * 0.065f, labelPaint)
            }
            canvas.restore()
            canvas.restore()
            postInvalidateDelayed(100L)
"""
if o.count(old_label) != 1:
    raise SystemExit(f"overlay label/restore anchor expected 1, found {o.count(old_label)}")
o = o.replace(old_label, new_label, 1)
overlay.write_text(o)

gradle = repo_root / "BlockBlastHelper/app/build.gradle.kts"
g = gradle.read_text()
if 'versionName = "0.8.0"' not in g:
    raise SystemExit("Expected base version 0.8.0")
g = g.replace("versionCode = 8", "versionCode = 9").replace('versionName = "0.8.0"', 'versionName = "0.9.0"')
gradle.write_text(g)

print("Applied v0.9.0: first actionable move only, measured overlay origin, exact cell list and tray piece label.")
