from pathlib import Path

repo_root = Path(__file__).resolve().parent
root = repo_root / "BlockBlastHelper/app/src/main/java/com/example/blockblasthelper"

def once(src, old, new, label):
    count = src.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    return src.replace(old, new, 1)

overlay = root / "OverlayService.kt"
s = overlay.read_text()
s = once(s,
"""            // Convert physical screenshot coordinates into this overlay view's local space.
            // Measure the real window origin rather than assuming a fixed status-bar height.
            val viewOrigin = IntArray(2)
            getLocationOnScreen(viewOrigin)
            canvas.save()
            canvas.translate(-viewOrigin[0].toFloat(), -viewOrigin[1].toFloat())
""",
"""            // Full-screen WindowManager view: draw directly in screen-sized local coordinates.
""", "remove duplicate screen-origin translation")
s = once(s,
"""            canvas.restore()
            postInvalidateDelayed(40L)
""",
"""            postInvalidateDelayed(40L)
""", "remove canvas restore")
overlay.write_text(s)

solver = root / "GameSolver.kt"
s = solver.read_text()
s = once(s,
"""        if (pieces.isEmpty()) return Plan(emptyList(), "กำลังรอชิ้นส่วนชุดใหม่ • อ่านกระดานต่อเนื่อง", boardLeft, boardTop, cellSize, stateSignature)
""",
"""        val scanDiagnostic = "อ่านกระดาน $occupiedCells/64 ช่อง • พบชิ้นส่วน \${pieces.size}/3"
        if (pieces.isEmpty()) return Plan(emptyList(), "ยังไม่พบชิ้นส่วน • $scanDiagnostic", boardLeft, boardTop, cellSize, stateSignature)
""", "diagnostic for empty tray")
s = once(s,
"""        if (best.moves.isEmpty()) return Plan(emptyList(), "ไม่มีชิ้นส่วนใดวางลงกระดานได้แล้ว", boardLeft, boardTop, cellSize, stateSignature)
""",
"""        if (best.moves.isEmpty()) return Plan(emptyList(), "ไม่มีชิ้นส่วนใดวางลงกระดานได้ • $scanDiagnostic", boardLeft, boardTop, cellSize, stateSignature)
""", "diagnostic for no placement")
s = once(s,
"""        val extra = "\\nพบชิ้นส่วนที่ยังเหลือ \${pieces.size} ชิ้น • คำนวณจากชิ้นที่เห็นจริง"
""",
"""        val extra = "\\n$scanDiagnostic • คำนวณจากชิ้นส่วนที่ตรวจพบจริง"
""", "diagnostic in summary")
solver.write_text(s)

gradle = repo_root / "BlockBlastHelper/app/build.gradle.kts"
g = gradle.read_text()
if 'versionName = "0.5.0"' not in g:
    raise SystemExit("Expected v0.5.0 versionName to bump")
g = g.replace("versionCode = 5", "versionCode = 6").replace('versionName = "0.5.0"', 'versionName = "0.6.0"')
gradle.write_text(g)

print("Applied v0.6.0 overlay-coordinate rollback and scan diagnostics.")
