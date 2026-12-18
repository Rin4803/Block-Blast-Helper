from pathlib import Path

p = Path("BlockBlastHelper/app/src/main/java/com/example/blockblasthelper/OverlayService.kt")
s = p.read_text()

def once(old, new, label):
    global s
    count = s.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    s = s.replace(old, new, 1)

once("        private val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG)\n", "", "remove filled hint paint")

once("""                glowPaint.strokeWidth = cell * 0.17f
                glowPaint.alpha = if (index == 0) 210 else 145
                glowPaint.maskFilter = android.graphics.BlurMaskFilter(cell * 0.15f, android.graphics.BlurMaskFilter.Blur.NORMAL)
                edgePaint.shader = shader
                edgePaint.strokeWidth = cell * 0.075f
""", """                glowPaint.strokeWidth = cell * 0.14f
                glowPaint.alpha = if (index == 0) 210 else 145
                glowPaint.maskFilter = android.graphics.BlurMaskFilter(cell * 0.08f, android.graphics.BlurMaskFilter.Blur.NORMAL)
                edgePaint.shader = shader
                edgePaint.strokeWidth = cell * 0.06f
""", "smaller edge glow")

once("""                fillPaint.color = when (index % 3) {
                    0 -> 0x5538E8FF
                    1 -> 0x55FF55D7
                    else -> 0x55A8FF45
                }
""", "", "remove fill color")

once("""                    val left = active.boardLeft + (move.col + cellPos.c) * cell + cell * 0.10f
                    val top = active.boardTop + (move.row + cellPos.r) * cell + cell * 0.10f
                    val rect = RectF(left, top, left + cell * 0.80f, top + cell * 0.80f)
                    val radius = cell * 0.16f
                    canvas.drawRoundRect(rect, radius, radius, fillPaint)
                    canvas.drawRoundRect(rect, radius, radius, glowPaint)
                    canvas.drawRoundRect(rect, radius, radius, edgePaint)
                }
                // A small numbered marker distinguishes the order when several pieces are planned.
                if (index < 3) {
                    val markerRadius = cell * 0.22f
                    val markerX = centerX
                    val markerY = centerY
                    val marker = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xDD17243A.toInt() }
                    canvas.drawCircle(markerX, markerY, markerRadius, marker)
                    labelPaint.textSize = cell * 0.28f
                    canvas.drawText("${index + 1}", markerX, markerY + cell * 0.095f, labelPaint)
                }
""", """                    // Keep tile centers clear because the reader samples there.
                    // Only the perimeter glows, so the guide is never read as a filled tile.
                    val left = active.boardLeft + (move.col + cellPos.c) * cell + cell * 0.08f
                    val top = active.boardTop + (move.row + cellPos.r) * cell + cell * 0.08f
                    val rect = RectF(left, top, left + cell * 0.84f, top + cell * 0.84f)
                    val radius = cell * 0.14f
                    canvas.drawRoundRect(rect, radius, radius, glowPaint)
                    canvas.drawRoundRect(rect, radius, radius, edgePaint)
                }
""", "outline only renderer")

once("""        ).apply { gravity = Gravity.TOP or Gravity.START }
        windowManager.addView(hintView, hintParams)
""", """        ).apply {
            gravity = Gravity.TOP or Gravity.START
            // Keep this non-touchable overlay below Android 12+'s obscuring-opacity limit.
            alpha = 0.72f
        }
        windowManager.addView(hintView, hintParams)
""", "allow game touches through hint layer")

p.write_text(s)
print("Applied v0.4.1 hint-only render and touch-through safety.")
