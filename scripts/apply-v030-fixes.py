from pathlib import Path

root = Path("BlockBlastHelper/app/src/main/java/com/example/blockblasthelper")
solver = root / "GameSolver.kt"
s = solver.read_text()

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return source.replace(old, new, 1)

s = replace_once(s,
"""            averageLuma(bitmap, boardLeft + (c + 0.5f) * cellSize, boardTop + (r + 0.5f) * cellSize, cellSize * 0.34f) > 112
""",
"""            isBoardTile(bitmap, boardLeft + (c + 0.5f) * cellSize, boardTop + (r + 0.5f) * cellSize, cellSize)
""", "board color sampling")
s = replace_once(s,
"""        val trayCenters = floatArrayOf(w * 0.208f, w * 0.523f, w * 0.792f)
""",
"""        val trayCenters = floatArrayOf(w * 0.208f, w * 0.500f, w * 0.768f)
""", "tray anchors")
s = replace_once(s,
"""            var bestCells = emptyList<Cell>()
            var bestOffset = 0f
""",
"""            var bestCells = emptyList<Cell>()
            var bestOffset = mini / 2f
""", "tray offset")
s = replace_once(s,
"""                if (found.size > bestCells.size || (found.size == bestCells.size && kotlin.math.abs(offset) < kotlin.math.abs(bestOffset))) {
""",
"""                if (found.size > bestCells.size || (found.size == bestCells.size && kotlin.math.abs(offset - mini / 2f) < kotlin.math.abs(bestOffset - mini / 2f))) {
""", "tray offset tie break")
s = replace_once(s,
"""            if (bestCells.isEmpty()) throw IllegalStateException("ตรวจไม่พบชิ้นส่วนที่ ${index + 1}; ให้เปิดหน้าที่มีชิ้นส่วนครบ 3 ชิ้น")
            if (!isConnected(bestCells)) {
                throw IllegalStateException("ตรวจพบรูปชิ้นส่วนที่ ${index + 1} ไม่ต่อเนื่อง ลองจัดหน้าจอเกมให้เห็นชิ้นส่วนครบ")
            }
""",
"""            if (bestCells.isEmpty()) continue
            if (!isConnected(bestCells)) continue
""", "allow used tray slots")
s = replace_once(s,
"""        val states = search(board, pieces, boardLeft, boardTop, cellSize, mini)
""",
"""        if (pieces.isEmpty()) return Plan(emptyList(), "กำลังรอชิ้นส่วนรอบใหม่ • อ่านกระดานต่อเนื่องอัตโนมัติ")
        val states = search(board, pieces, boardLeft, boardTop, cellSize, mini)
""", "empty tray")
s = replace_once(s,
"""        val extra = if (best.moves.size < 3) "\\nคำเตือน: วางได้เพียง ${best.moves.size}/3 ชิ้น; ชิ้นที่เหลือไม่มีตำแหน่งวางต่อ" else "\\nมีลำดับที่วางครบทั้ง 3 ชิ้นได้"
""",
"""        val extra = "\\nพบชิ้นส่วนที่ยังเหลือ ${pieces.size} ชิ้น • คำนวณจากชิ้นที่เห็นจริง"
""", "partial piece summary")
s = replace_once(s,
"""    private fun isPieceTile(bitmap: Bitmap, cx: Float, cy: Float, unit: Float): Boolean {
        val (red, green, blue) = averageRgb(bitmap, cx, cy, unit * 0.46f)
        return red > 168 && green > 126 && blue > 82 && (red + green + blue) / 3 > 137
    }
""",
"""    private fun isBoardTile(bitmap: Bitmap, cx: Float, cy: Float, unit: Float): Boolean {
        val (red, green, blue) = averageRgb(bitmap, cx, cy, unit * 0.30f)
        return green > 145f && green > red * 1.12f && green > blue * 1.04f && (green - red) > 24f
    }

    private fun isPieceTile(bitmap: Bitmap, cx: Float, cy: Float, unit: Float): Boolean {
        val (red, green, blue) = averageRgb(bitmap, cx, cy, unit * 0.40f)
        return green > 145f && green > red * 1.16f && green > blue * 1.08f &&
            (green - red) > 24f && (green - blue) > 15f
    }
""", "green block classifier")
solver.write_text(s)

overlay = root / "OverlayService.kt"
s = overlay.read_text()
s = replace_once(s, "    private var partialAutoConfirmUntil = 0L\n", "", "remove partial confirmation")
s = replace_once(s,
"""    private var planCreatedAt = 0L
    private var lastScanRequestAt = 0L
""",
"""    private var planCreatedAt = 0L
    private var autoMode = false
    private var hintsEnabled = true
    private var menuExpanded = true
    private lateinit var controls: LinearLayout
    private var lastScanRequestAt = 0L
""", "overlay state")
s = replace_once(s,
"""            setOnClickListener { toggleMenu() }
""", "", "remove header click listener")
s = replace_once(s,
"""        val firstRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        firstRow.addView(makeButton("เปิดเกม") { openSelectedGame() })
        firstRow.addView(makeButton("สแกน") { scanBoard(isRealtime = false) })
        firstRow.addView(makeButton("แนะนำ") { showPlan() })

        val secondRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        secondRow.addView(makeButton("AUTO") { runAuto() })
        secondRow.addView(makeButton("ปิดปุ่มลอย") { stopSelf() })

        container.addView(header)
        container.addView(gameState)
        container.addView(status)
        container.addView(firstRow)
        container.addView(secondRow)
""",
"""        val firstRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        firstRow.addView(makeButton("ย่อเมนู") { toggleMenu() })
        val autoButton = makeButton("AUTO: ปิด") { }
        autoButton.setOnClickListener { toggleAutoMode(autoButton) }
        firstRow.addView(autoButton)
        val hintButton = makeButton("คำแนะนำ: เปิด") { }
        hintButton.setOnClickListener { toggleHints(hintButton) }
        firstRow.addView(hintButton)

        controls = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(gameState)
            addView(status)
            addView(firstRow)
            addView(makeButton("ปิดปุ่มลอย") { stopSelf() })
        }
        container.addView(header)
        container.addView(controls)
""", "simplify overlay controls")
s = s.replace("                planCreatedAt = 0L\n                gameState.text = if (selectedPackage == null)", "                planCreatedAt = 0L\n                autoMode = false\n                gameState.text = if (selectedPackage == null)")
s = s.replace("            planCreatedAt = 0L\n            gameState.text = \"รอเข้าเกมที่เลือก\"", "            planCreatedAt = 0L\n            autoMode = false\n            gameState.text = \"รอเข้าเกมที่เลือก\"")
start = s.find("    private fun openSelectedGame() {")
end = s.find("    private fun scanBoard(isRealtime: Boolean) {")
if start < 0 or end < 0: raise SystemExit("remove open game method: markers missing")
s = s[:start] + s[end:]
start = s.find("    private fun showPlan() {")
end = s.find("    private fun runAuto() {")
if start < 0 or end < 0: raise SystemExit("remove show plan method: markers missing")
s = s[:start] + s[end:]
s = replace_once(s,
"""                        setStatus(result.summary)
                    }
""",
"""                        if (hintsEnabled) setStatus(result.summary)
                        if (autoMode && targetIsForeground && !autoRunning && result.moves.isNotEmpty()) {
                            mainHandler.postDelayed({ runAuto() }, 250L)
                        }
                    }
""", "auto after scan")
s = replace_once(s,
"""        if (current == null || current.moves.isEmpty()) {
            setStatus("ยังไม่มีแผนวาง กรุณารอการสแกนหรือกดสแกน")
            return
        }
""",
"""        if (current == null || current.moves.isEmpty()) {
            if (autoMode) setStatus("กำลังรอชิ้นส่วนชุดถัดไป...")
            return
        }
""", "empty plan handling")
start = s.find("        if (current.moves.size < 3) {")
end = s.find("        val accessibility = AutoAccessibilityService.instance", start)
if start < 0 or end < 0: raise SystemExit("remove 3-piece confirmation: markers missing")
s = s[:start] + s[end:]
s = replace_once(s,
"""            setStatus(if (success) "วางตามแผนแล้ว • กำลังอ่านกระดานรอบใหม่" else "การลากถูกยกเลิก • กำลังอ่านกระดานใหม่")
            lastScanRequestAt = 0L
""",
"""            setStatus(if (success) "วางแล้ว • อ่านกระดานและชิ้นส่วนที่เหลือต่ออัตโนมัติ" else "การลากถูกยกเลิก • กำลังอ่านใหม่")
            lastScanRequestAt = 0L
            if (autoMode && targetIsForeground) mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 850L)
""", "scan after placing")
s = replace_once(s,
"""    private fun setStatus(message: String) {
""",
"""    private fun toggleMenu() {
        menuExpanded = !menuExpanded
        controls.visibility = if (menuExpanded) View.VISIBLE else View.GONE
    }

    private fun toggleAutoMode(button: Button) {
        autoMode = !autoMode
        button.text = if (autoMode) "AUTO: เปิด" else "AUTO: ปิด"
        if (autoMode) {
            setStatus("เปิดโหมด AUTO แล้ว • ระบบจะอ่านและวางชิ้นส่วนที่ตรวจพบเอง")
            if (targetIsForeground) scanBoard(isRealtime = true)
        } else {
            setStatus("ปิดโหมด AUTO แล้ว • ยังอ่านคำแนะนำต่อเนื่อง")
        }
    }

    private fun toggleHints(button: Button) {
        hintsEnabled = !hintsEnabled
        button.text = if (hintsEnabled) "คำแนะนำ: เปิด" else "คำแนะนำ: ปิด"
        status.visibility = if (hintsEnabled) View.VISIBLE else View.GONE
    }

    private fun setStatus(message: String) {
""", "overlay toggles")
s = replace_once(s,
"""            status.text = message
""",
"""            status.text = message
            status.visibility = if (hintsEnabled) View.VISIBLE else View.GONE
""", "hint visibility")
s = replace_once(s,
"""                MotionEvent.ACTION_MOVE -> {
                    params.x = initialX + (event.rawX - startX).toInt()
                    params.y = initialY + (event.rawY - startY).toInt()
                    panel?.let { windowManager.updateViewLayout(it, params) }
                    return true
                }
""",
"""                MotionEvent.ACTION_MOVE -> {
                    params.x = initialX + (event.rawX - startX).toInt()
                    params.y = initialY + (event.rawY - startY).toInt()
                    panel?.let { windowManager.updateViewLayout(it, params) }
                    return true
                }
                MotionEvent.ACTION_UP -> {
                    val moved = kotlin.math.abs(event.rawX - startX) + kotlin.math.abs(event.rawY - startY)
                    if (moved < dp(8)) toggleMenu()
                    return true
                }
""", "header tap to expand")
overlay.write_text(s)

build = Path("BlockBlastHelper/app/build.gradle.kts")
b = build.read_text().replace("versionCode = 2", "versionCode = 3").replace('versionName = "0.2.0"', 'versionName = "0.3.0"')
build.write_text(b)
print("Applied v0.3.0 source updates.")
