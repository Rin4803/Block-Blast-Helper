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

# CaptureService: throttle bitmap allocations. ImageReader can deliver 30-60 frames/sec,
# while the helper only needs one new image roughly twice per second.
capture = root / "CaptureService.kt"
s = capture.read_text()
s = replace_once(s,
"""    private var handler: Handler? = null
""",
"""    private var handler: Handler? = null
    private var lastBitmapBuildAtMs = 0L
""", "capture throttle field")

s = replace_once(s,
"""        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(51, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
        } else {
            startForeground(51, notification)
        }

        val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, 0) ?: 0
""",
"""        try {
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(51, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
            } else {
                startForeground(51, notification)
            }
        } catch (error: Exception) {
            isCapturing = false
            stopSelf(startId)
            return START_NOT_STICKY
        }

        val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, 0) ?: 0
""", "guard foreground service startup")

s = replace_once(s,
"""            reader!!.setOnImageAvailableListener({ source ->
                val image = source.acquireLatestImage() ?: return@setOnImageAvailableListener
                try {
                    val plane = image.planes[0]
""",
"""            reader!!.setOnImageAvailableListener({ source ->
                val image = source.acquireLatestImage() ?: return@setOnImageAvailableListener
                try {
                    val now = SystemClock.elapsedRealtime()
                    if (now - lastBitmapBuildAtMs < 450L) {
                        return@setOnImageAvailableListener
                    }
                    lastBitmapBuildAtMs = now
                    val plane = image.planes[0]
""", "throttle image conversion")

s = replace_once(s,
"""    override fun onDestroy() {
        isCapturing = false
        display?.release()
        reader?.close()
        projection?.stop()
        thread?.quitSafely()
        synchronized(bitmapLock) {
            latestBitmap?.recycle()
            latestBitmap = null
            lastFrameAtMs = 0L
        }
        super.onDestroy()
    }
""",
"""    override fun onDestroy() {
        isCapturing = false
        try { reader?.setOnImageAvailableListener(null, null) } catch (_: Exception) {}
        try { display?.release() } catch (_: Exception) {}
        try { reader?.close() } catch (_: Exception) {}
        try { projection?.stop() } catch (_: Exception) {}
        try { thread?.quitSafely() } catch (_: Exception) {}
        display = null
        reader = null
        projection = null
        handler = null
        thread = null
        lastBitmapBuildAtMs = 0L
        synchronized(bitmapLock) {
            latestBitmap?.let { if (!it.isRecycled) it.recycle() }
            latestBitmap = null
            lastFrameAtMs = 0L
        }
        try { stopForeground(true) } catch (_: Exception) {}
        super.onDestroy()
    }
""", "defensive capture teardown")
capture.write_text(s)

# OverlayService: make every delayed scan and worker completion lifecycle-safe.
overlay = root / "OverlayService.kt"
s = overlay.read_text()
s = replace_once(s,
"""    private var autoRunning = false
    private lateinit var params: WindowManager.LayoutParams
""",
"""    private var autoRunning = false
    @Volatile private var serviceDestroyed = false
    private var pendingScanTask: Runnable? = null
    private lateinit var params: WindowManager.LayoutParams
""", "overlay lifecycle state")

s = replace_once(s,
"""        override fun run() {
            pollForegroundAndScan()
            mainHandler.postDelayed(this, 1_200L)
        }
""",
"""        override fun run() {
            if (serviceDestroyed) return
            try {
                pollForegroundAndScan()
            } catch (error: Exception) {
                setStatus("ระบบตรวจจับสะดุด • กำลังลองใหม่")
            }
            if (!serviceDestroyed) mainHandler.postDelayed(this, 1_500L)
        }
""", "guard polling loop")

s = replace_once(s,
"""        super.onCreate()
        instance = this
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        createPanel()
        mainHandler.post(realtimeLoop)
""",
"""        super.onCreate()
        serviceDestroyed = false
        instance = this
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        try {
            createPanel()
        } catch (error: Exception) {
            if (instance === this) instance = null
            stopSelf()
            return
        }
        mainHandler.post(realtimeLoop)
""", "guard overlay window creation")

scan_method = """    private fun scanBoard(isRealtime: Boolean) {
        if (serviceDestroyed || autoRunning || !analyzing.compareAndSet(false, true)) return
        lastScanRequestAt = System.currentTimeMillis()

        if (!CaptureService.isCapturing || CaptureService.frameAgeMs() > 2_500L) {
            analyzing.set(false)
            if (!isRealtime) setStatus("ยังไม่มีภาพสด • กลับไปเริ่มจับภาพหน้าจอในแอป Helper")
            return
        }

        val wasHintVisible = hintView?.visibility == View.VISIBLE
        if (wasHintVisible) hintView?.visibility = View.GONE
        if (!isRealtime) setStatus("กำลังอ่านกระดานและชิ้นส่วน...")

        val frameTask = Runnable {
            pendingScanTask = null
            if (serviceDestroyed) {
                analyzing.set(false)
            } else {
                val bitmap = CaptureService.getLatestFrame()
                if (wasHintVisible && hintsEnabled && targetIsForeground && !serviceDestroyed) {
                    hintView?.visibility = View.VISIBLE
                }

                if (bitmap == null) {
                    analyzing.set(false)
                    if (!isRealtime) setStatus("ยังไม่ได้รับภาพจาก Android")
                } else {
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
                                                    setStatus("กระดานไม่เปลี่ยนหลังวาง • หยุด AUTO เพื่อป้องกันการทำงานซ้ำ")
                                                    plan = result
                                                    hintView?.updatePlan(if (hintsEnabled) result else null)
                                                } else {
                                                    setStatus("กำลังตรวจซ้ำว่าชิ้นส่วนลงช่องแล้วหรือยัง...")
                                                    mainHandler.postDelayed({ scanBoard(isRealtime = true) }, 900L)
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
                                                    mainHandler.postDelayed({ runAuto() }, 400L)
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
                    } catch (error: java.util.concurrent.RejectedExecutionException) {
                        if (!bitmap.isRecycled) bitmap.recycle()
                        analyzing.set(false)
                    } catch (error: Exception) {
                        if (!bitmap.isRecycled) bitmap.recycle()
                        analyzing.set(false)
                        if (!serviceDestroyed && !isRealtime) setStatus("เริ่มอ่านภาพไม่ได้")
                    }
                }
            }
        }
        pendingScanTask = frameTask
        mainHandler.postDelayed(frameTask, 140L)
    }

"""
start = s.index("    private fun scanBoard(isRealtime: Boolean) {")
end = s.index("    private fun runAuto() {", start)
s = s[:start] + scan_method + s[end:]

s = replace_once(s,
"""    private fun runAuto() {
        val current = plan
""",
"""    private fun runAuto() {
        if (serviceDestroyed) return
        val current = plan
""", "guard auto entry")

s = replace_once(s,
"""        accessibility.performMoves(listOf(current.moves.first())) { success ->
            autoRunning = false
""",
"""        accessibility.performMoves(listOf(current.moves.first())) { success ->
            if (serviceDestroyed) return@performMoves
            autoRunning = false
""", "guard gesture completion")

s = replace_once(s,
"""    private fun setStatus(message: String) {
        if (lastMessage != message) {
""",
"""    private fun setStatus(message: String) {
        if (serviceDestroyed || !::status.isInitialized) return
        if (lastMessage != message) {
""", "guard status after destroy")

s = replace_once(s,
"""                    panel?.let { windowManager.updateViewLayout(it, params) }
                    return true
""",
"""                    try {
                        panel?.let { windowManager.updateViewLayout(it, params) }
                    } catch (_: Exception) {
                        stopSelf()
                    }
                    return true
""", "guard panel layout update")

s = replace_once(s,
"""    override fun onDestroy() {
        mainHandler.removeCallbacks(realtimeLoop)
        analyzer.shutdownNow()
        panel?.let { try { windowManager.removeView(it) } catch (_: Exception) {} }
""",
"""    override fun onDestroy() {
        serviceDestroyed = true
        autoMode = false
        autoRunning = false
        mainHandler.removeCallbacksAndMessages(null)
        pendingScanTask?.let { mainHandler.removeCallbacks(it) }
        pendingScanTask = null
        analyzing.set(false)
        if (instance === this) instance = null
        analyzer.shutdownNow()
        panel?.let { try { windowManager.removeView(it) } catch (_: Exception) {} }
""", "safe overlay teardown")

s = replace_once(s,
"""            postInvalidateDelayed(40L)
""",
"""            postInvalidateDelayed(100L)
""", "reduce rainbow redraw load")
overlay.write_text(s)

# Increment app version for this crash-resilience build.
gradle = repo_root / "BlockBlastHelper/app/build.gradle.kts"
g = gradle.read_text()
if 'versionName = "0.6.0"' not in g:
    raise SystemExit("Expected v0.6.0 version before bump")
g = g.replace("versionCode = 6", "versionCode = 7").replace('versionName = "0.6.0"', 'versionName = "0.7.0"')
gradle.write_text(g)

print("Applied v0.7.0 crash-resilience changes.")
