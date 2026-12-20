package com.smallapps.documentscanner

import android.app.Activity
import android.graphics.ImageFormat
import android.hardware.Camera
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.ViewGroup
import com.smallapps.common.OldCameraMath

/**
 * The back camera through the old android.hardware.Camera API: a preview in a [SurfaceView] and full-size JPEG
 * pictures. (The shared OldCamera shows a preview only; a scanner also needs Camera.takePicture.)
 * Open in onResume after the CAMERA permission, [release] in onPause. Every camera call is wrapped, so a busy or
 * missing camera gives [onProblem] a friendly message instead of a crash.
 */
@Suppress("DEPRECATION")
class DocCamera(private val activity: Activity, private val onProblem: (String) -> Unit) : SurfaceHolder.Callback {
    val view = SurfaceView(activity)
    private var camera: Camera? = null
    private var surfaceReady = false
    private var previewing = false
    private var taking = false
    private var autoFocus = false
    var frameWidth = 0; private set
    var frameHeight = 0; private set
    var pictureWidth = 0; private set
    var pictureHeight = 0; private set
    var turn = 0; private set
    var hasTorch = false; private set
    var torchOn = false; private set
    var maxHeight = 900

    init {
        view.holder.addCallback(this)
        view.setOnClickListener { try { if (previewing) camera?.autoFocus { _, _ -> } } catch (e: RuntimeException) { } }
    }

    val isOpen get() = camera != null
    val isPreviewing get() = camera != null && previewing

    fun open(): Boolean {
        if (camera != null) return true
        val n = try { Camera.getNumberOfCameras() } catch (e: RuntimeException) { 0 }
        if (n == 0) { onProblem("This phone has no camera that apps can use. Use Import photo instead."); return false }
        val info = Camera.CameraInfo()
        var id = 0
        for (i in 0 until n) { Camera.getCameraInfo(i, info); if (info.facing == Camera.CameraInfo.CAMERA_FACING_BACK) { id = i; break } }
        Camera.getCameraInfo(id, info)
        val c = try { Camera.open(id) } catch (e: RuntimeException) { null }
        if (c == null) { onProblem("The camera is busy: another app may be using it. Close that app and come back."); return false }
        camera = c
        try {
            val p = c.parameters
            val pv = OldCameraMath.choosePreviewSize(p.supportedPreviewSizes.map { it.width to it.height }, 1280, 720)
                ?: (p.previewSize.width to p.previewSize.height)
            p.setPreviewSize(pv.first, pv.second)
            val pic = Pixels.choosePictureSize(p.supportedPictureSizes.map { it.width to it.height })
            if (pic != null) p.setPictureSize(pic.first, pic.second)
            p.pictureFormat = ImageFormat.JPEG
            p.jpegQuality = 92
            val modes = p.supportedFocusModes ?: emptyList<String>()
            autoFocus = false
            when {
                Camera.Parameters.FOCUS_MODE_AUTO in modes -> { p.focusMode = Camera.Parameters.FOCUS_MODE_AUTO; autoFocus = true }
                Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE in modes -> p.focusMode = Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE
            }
            val rotation = when (activity.windowManager.defaultDisplay.rotation) { Surface.ROTATION_90 -> 90; Surface.ROTATION_180 -> 180; Surface.ROTATION_270 -> 270; else -> 0 }
            turn = OldCameraMath.displayOrientation(info.orientation, rotation, info.facing == Camera.CameraInfo.CAMERA_FACING_FRONT)
            // Asks the camera to store the picture upright; some phones turn the pixels, others only write it in the
            // picture's EXIF orientation, which is read back when the picture is opened.
            p.setRotation(turn)
            c.parameters = p
            val q = c.parameters
            frameWidth = q.previewSize.width; frameHeight = q.previewSize.height
            pictureWidth = q.pictureSize.width; pictureHeight = q.pictureSize.height
            hasTorch = q.supportedFlashModes?.contains(Camera.Parameters.FLASH_MODE_TORCH) == true
            torchOn = false
            c.setDisplayOrientation(turn)
        } catch (e: RuntimeException) {
            release(); onProblem("The camera could not be set up. Try closing other camera apps, or use Import photo."); return false
        }
        fitView()
        if (surfaceReady) start()
        return true
    }

    fun release() {
        val c = camera ?: return
        camera = null
        previewing = false; taking = false; torchOn = false
        try { c.stopPreview() } catch (e: RuntimeException) { }
        c.release()
    }

    fun torch(on: Boolean): Boolean {
        val c = camera ?: return false
        if (!hasTorch) return false
        return try {
            val p = c.parameters
            p.flashMode = if (on) Camera.Parameters.FLASH_MODE_TORCH else Camera.Parameters.FLASH_MODE_OFF
            c.parameters = p
            torchOn = on; true
        } catch (e: RuntimeException) { torchOn = false; false }
    }

    /** Focuses (where the camera can) and takes a full-size JPEG; [done] gets its bytes on the main thread. */
    fun take(done: (ByteArray) -> Unit) {
        val c = camera ?: return
        if (!previewing || taking) return
        taking = true
        val shoot = {
            try {
                c.takePicture(null, null) { data, _ ->
                    taking = false; previewing = false
                    if (data == null || data.isEmpty()) onProblem("The camera gave no picture. Try again.") else done(data)
                }
            } catch (e: RuntimeException) { taking = false; onProblem("The picture could not be taken. Try again.") }
        }
        if (autoFocus) {
            // Some cameras never answer a focus request: the picture is then taken anyway after 2.5 seconds.
            var shot = false
            val once = { if (!shot && camera === c) { shot = true; shoot() } }
            try { c.autoFocus { _, _ -> once() } } catch (e: RuntimeException) { once() }
            view.postDelayed({ once() }, 2500)
        } else shoot()
    }

    /** Starts the moving picture again (after a picture was taken, the camera stops it). */
    fun restart() { if (camera != null && surfaceReady && !previewing) start() }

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
            c.startPreview()
            previewing = true
        } catch (e: Exception) {
            onProblem("The camera picture could not be started.")
        }
    }

    override fun surfaceCreated(holder: SurfaceHolder) { surfaceReady = true; if (camera != null && !previewing && !taking) start() }
    override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {}
    override fun surfaceDestroyed(holder: SurfaceHolder) {
        surfaceReady = false
        if (taking) return
        try { camera?.stopPreview() } catch (e: RuntimeException) { }
        previewing = false
    }
}
