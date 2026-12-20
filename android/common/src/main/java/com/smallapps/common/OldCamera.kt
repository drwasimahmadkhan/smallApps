package com.smallapps.common

import android.app.Activity
import android.graphics.ImageFormat
import android.hardware.Camera
import android.os.Handler
import android.os.Looper
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.ViewGroup

/**
 * The back camera shown in a [SurfaceView] through the old android.hardware.Camera API, which works on every
 * Android version this project supports and compiles against the API 16 stubs of the local check.
 *
 * Call [open] in onResume (after the CAMERA permission is allowed) and [release] in onPause, so the camera is
 * never held while the app is in the background. Every camera call is wrapped: a busy or missing camera gives
 * [onProblem] a friendly message instead of a crash. With [onFrame] set, each preview frame (NV21: the first
 * width x height bytes are the luminance) is handed over on the main thread; give the buffer back with [giveBack]
 * when done, so the camera can fill it again.
 */
@Suppress("DEPRECATION")
class OldCamera(private val activity: Activity, private val onProblem: (String) -> Unit) : SurfaceHolder.Callback {
    val view = SurfaceView(activity)
    private var camera: Camera? = null
    private var surfaceReady = false
    private var previewing = false
    private var buffersGiven = false
    private val ui = Handler(Looper.getMainLooper())
    private val focusLoop = object : Runnable {
        override fun run() {
            val c = camera ?: return
            try { c.autoFocus { _, _ -> } } catch (e: RuntimeException) { }
            ui.postDelayed(this, 2500)
        }
    }
    private var autoFocusLoop = false

    /** Preview frames as the camera sends them (landscape on most phones), and how far they are turned on screen. */
    var frameWidth = 0; private set
    var frameHeight = 0; private set
    var turn = 0; private set

    /** Each preview frame (data, width, height), while set; null for a plain preview. */
    var onFrame: ((ByteArray, Int, Int) -> Unit)? = null

    /** Largest height of the preview on screen, in pixels; the width follows the picture's shape. */
    var maxHeight = 900

    var zoomRatios: List<Int> = listOf(100); private set
    var zoomIndex = 0; private set
    var hasTorch = false; private set
    var torchOn = false; private set
    /** Field of view across the frame's long and short side, in degrees (0 when the camera does not say). */
    var wideAngle = 0f; private set
    var narrowAngle = 0f; private set

    init {
        view.holder.addCallback(this)
        view.setOnClickListener { focusOnce() }
    }

    val isOpen get() = camera != null

    /** Opens the back camera; false (and [onProblem] says why) when it cannot. */
    fun open(): Boolean {
        if (camera != null) return true
        val n = try { Camera.getNumberOfCameras() } catch (e: RuntimeException) { 0 }
        if (n == 0) { onProblem("This phone has no camera that apps can use."); return false }
        val info = Camera.CameraInfo()
        var id = 0
        for (i in 0 until n) { Camera.getCameraInfo(i, info); if (info.facing == Camera.CameraInfo.CAMERA_FACING_BACK) { id = i; break } }
        Camera.getCameraInfo(id, info)
        val c = try { Camera.open(id) } catch (e: RuntimeException) { null }
        if (c == null) { onProblem("The camera is busy: another app may be using it. Close that app and come back."); return false }
        camera = c
        buffersGiven = false
        try {
            val p = c.parameters
            val size = OldCameraMath.choosePreviewSize(p.supportedPreviewSizes.map { it.width to it.height }, 1280, 720)
                ?: (p.previewSize.width to p.previewSize.height)
            p.setPreviewSize(size.first, size.second)
            p.previewFormat = ImageFormat.NV21
            val modes = p.supportedFocusModes ?: emptyList<String>()
            autoFocusLoop = false
            when {
                Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE in modes -> p.focusMode = Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE
                Camera.Parameters.FOCUS_MODE_AUTO in modes -> { p.focusMode = Camera.Parameters.FOCUS_MODE_AUTO; autoFocusLoop = true }
            }
            c.parameters = p
            val q = c.parameters
            frameWidth = q.previewSize.width; frameHeight = q.previewSize.height
            zoomRatios = if (q.isZoomSupported) q.zoomRatios.toList() else listOf(100)
            zoomIndex = 0
            hasTorch = q.supportedFlashModes?.contains(Camera.Parameters.FLASH_MODE_TORCH) == true
            torchOn = false
            wideAngle = q.horizontalViewAngle; narrowAngle = q.verticalViewAngle
            val rotation = when (activity.windowManager.defaultDisplay.rotation) { Surface.ROTATION_90 -> 90; Surface.ROTATION_180 -> 180; Surface.ROTATION_270 -> 270; else -> 0 }
            turn = OldCameraMath.displayOrientation(info.orientation, rotation, info.facing == Camera.CameraInfo.CAMERA_FACING_FRONT)
            c.setDisplayOrientation(turn)
        } catch (e: RuntimeException) {
            release(); onProblem("The camera could not be set up. Try closing other camera apps."); return false
        }
        fitView()
        if (surfaceReady) start()
        return true
    }

    /** Stops the preview and lets other apps use the camera. */
    fun release() {
        ui.removeCallbacks(focusLoop)
        val c = camera ?: return
        camera = null
        previewing = false
        torchOn = false
        try { c.setPreviewCallbackWithBuffer(null) } catch (e: RuntimeException) { }
        try { c.stopPreview() } catch (e: RuntimeException) { }
        c.release()
    }

    /** Gives a frame's buffer back to the camera after [onFrame] is done with it. */
    fun giveBack(buffer: ByteArray) {
        val c = camera ?: return
        if (buffer.size == frameWidth * frameHeight * 3 / 2) try { c.addCallbackBuffer(buffer) } catch (e: RuntimeException) { }
    }

    /** Stops the moving picture (to hold still what is on screen) or starts it again. */
    fun freeze(on: Boolean) {
        val c = camera ?: return
        try {
            if (on && previewing) { c.stopPreview(); previewing = false; ui.removeCallbacks(focusLoop) }
            else if (!on && !previewing) start()
        } catch (e: RuntimeException) { }
    }

    val frozen get() = camera != null && !previewing

    fun setZoom(index: Int) {
        val c = camera ?: return
        val i = index.coerceIn(0, zoomRatios.size - 1)
        try {
            val p = c.parameters
            if (!p.isZoomSupported) return
            p.zoom = i
            c.parameters = p
            zoomIndex = i
        } catch (e: RuntimeException) { }
    }

    /** Switches the flash on as a steady light; false when this camera has none or it failed. */
    fun torch(on: Boolean): Boolean {
        val c = camera ?: return false
        if (!hasTorch) return false
        return try {
            val p = c.parameters
            p.flashMode = if (on) Camera.Parameters.FLASH_MODE_TORCH else Camera.Parameters.FLASH_MODE_OFF
            c.parameters = p
            torchOn = on
            true
        } catch (e: RuntimeException) { torchOn = false; false }
    }

    fun focusOnce() {
        val c = camera ?: return
        if (!previewing) return
        try { c.autoFocus { _, _ -> } } catch (e: RuntimeException) { }
    }

    /** Sizes the view to the picture's shape (turned for the screen) within the parent's width and [maxHeight]. */
    private fun fitView() {
        view.post {
            val parentW = (view.parent as? ViewGroup)?.width ?: view.width
            if (parentW <= 0 || frameWidth <= 0) return@post
            val sideways = turn == 90 || turn == 270
            val shownW = if (sideways) frameHeight else frameWidth
            val shownH = if (sideways) frameWidth else frameHeight
            var w = parentW
            var h = w * shownH / shownW
            if (h > maxHeight) { h = maxHeight; w = h * shownW / shownH }
            val lp = view.layoutParams ?: return@post
            lp.width = w; lp.height = h
            view.layoutParams = lp
        }
    }

    private fun start() {
        val c = camera ?: return
        try {
            c.setPreviewDisplay(view.holder)
            if (onFrame != null) {
                val size = frameWidth * frameHeight * 3 / 2
                if (!buffersGiven) { c.addCallbackBuffer(ByteArray(size)); c.addCallbackBuffer(ByteArray(size)); buffersGiven = true }
                c.setPreviewCallbackWithBuffer { data, _ -> if (data != null) onFrame?.invoke(data, frameWidth, frameHeight) }
            }
            c.startPreview()
            previewing = true
            if (autoFocusLoop) { ui.removeCallbacks(focusLoop); ui.postDelayed(focusLoop, 800) }
        } catch (e: Exception) {
            onProblem("The camera picture could not be started.")
        }
    }

    override fun surfaceCreated(holder: SurfaceHolder) { surfaceReady = true; if (camera != null && !previewing) start() }
    override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {}
    override fun surfaceDestroyed(holder: SurfaceHolder) {
        surfaceReady = false
        try { camera?.stopPreview() } catch (e: RuntimeException) { }
        previewing = false
    }
}
