package com.smallapps.textscannerocr

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.OldCamera
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity
import java.io.InputStream

/**
 * Pick a photo (or read a camera frame), read it with [Ocr] on a worker thread, and show the text in an editable
 * box with Copy, Share and "Tidy up below". Nothing runs in the background: the camera and the worker stop in onPause.
 * Photos are read on the phone only; nothing is saved or sent anywhere unless the user shares the text.
 */
class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private val ui = Handler(Looper.getMainLooper())
    private var worker: HandlerThread? = null
    private var work: Handler? = null
    @Volatile private var busy = false
    @Volatile private var grabFrame = false
    private var lastImage: GreyImage? = null

    private lateinit var status: TextView
    private lateinit var preview: ImageView
    private lateinit var output: EditText
    private lateinit var turnBtn: Button
    private lateinit var camBox: LinearLayout
    private lateinit var refused: LinearLayout
    private lateinit var torchBtn: Button
    private lateinit var cam: OldCamera
    private var cameraOn = false

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        box.addView(text(LIMITS, 13f, muted))
        val pick = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        pick.addView(compactButton("Pick photo") { pickPhoto() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        pick.addView(compactButton("Camera") { toggleCamera() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(pick, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })

        camBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
        cam = OldCamera(this) { msg -> status.text = msg }
        cam.maxHeight = dp(360)
        cam.onFrame = { data, w, h -> onFrame(data, w, h) }
        camBox.addView(cam.view, LinearLayout.LayoutParams(MATCH_PARENT, dp(280)).apply { gravity = Gravity.CENTER_HORIZONTAL })
        val camRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        camRow.addView(compactButton("Read this") { grabFrame = true; status.text = "Hold still…" }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        torchBtn = compactButton("Light on") { toggleTorch() }
        camRow.addView(torchBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        camBox.addView(camRow, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        camBox.addView(text("The camera shows a small picture (about 1280 x 720), so bring it close: a few lines filling the frame. " +
            "For a whole page, take a photo with your camera app and use Pick photo.", 12f, muted))
        box.addView(camBox, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        refused = permissionNotice("Reading with the camera needs ${Permissions.describe(Permissions.CAMERA)}. " +
            "Pick photo works without it.") { requestPermission(Permissions.CAMERA) { startCamera() } }
        box.addView(refused)

        preview = ImageView(this).apply { adjustViewBounds = true; visibility = View.GONE }
        box.addView(preview, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        status = text("Pick a photo of printed text, or use the camera.", 14f, ink).apply { setPadding(0, dp(8), 0, dp(4)) }
        box.addView(status)

        output = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            minLines = 5
            setGravity(Gravity.TOP or Gravity.START)
            hint = "The text read from the photo appears here. You can correct it before you copy it."
            setText(store().getString("text", ""))
        }
        box.addView(output, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val acts = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        acts.addView(compactButton("Copy") { copy() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        acts.addView(compactButton("Share") { share() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        acts.addView(compactButton("Tidy up below") { tidyBelow() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1.4f))
        box.addView(acts, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        turnBtn = compactButton("Turn photo 90° and read again") { turnAndRead() }
        turnBtn.visibility = View.GONE
        box.addView(turnBtn, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        return box
    }

    // ----- picking a photo -----

    private fun pickPhoto() {
        if (busy) return
        val i = Intent(Intent.ACTION_GET_CONTENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE)
        try { startActivityForResult(Intent.createChooser(i, "Pick a photo of printed text"), PICK) } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "No app to pick photos was found on this phone.", Toast.LENGTH_LONG).show()
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PICK || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        if (cameraOn) stopCamera()
        status.text = "Reading the photo…"
        runWork {
            val picture = try { loadPhoto(uri) } catch (e: OutOfMemoryError) { null } catch (e: Exception) { null }
            if (picture == null) {
                ui.post { busy = false; status.text = "That photo could not be opened. Try another one (JPG or PNG)." }
                return@runWork
            }
            val (grey, thumb) = picture
            ui.post { preview.setImageBitmap(thumb); preview.visibility = View.VISIBLE }
            readNow(grey)
        }
    }

    /** Decodes the photo at most [Ocr.MAX_SIDE] pixels long, upright by its EXIF tag, as grey; plus a small preview. */
    private fun loadPhoto(uri: Uri): Pair<GreyImage, Bitmap>? {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        open(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null
        val opts = BitmapFactory.Options().apply { inSampleSize = sampleStep(maxOf(bounds.outWidth, bounds.outHeight)) }
        var bmp = open(uri)?.use { BitmapFactory.decodeStream(it, null, opts) } ?: return null
        val longest = maxOf(bmp.width, bmp.height)
        if (longest > Ocr.MAX_SIDE) {
            val f = Ocr.MAX_SIDE.toDouble() / longest
            val scaled = Bitmap.createScaledBitmap(bmp, maxOf(1, (bmp.width * f).toInt()), maxOf(1, (bmp.height * f).toInt()), true)
            if (scaled !== bmp) bmp.recycle()
            bmp = scaled
        }
        val w = bmp.width
        val h = bmp.height
        val px = IntArray(w * h)
        bmp.getPixels(px, 0, w, 0, 0, w, h)
        val tf = 480.0 / maxOf(w, h)
        val thumb = if (tf < 1) Bitmap.createScaledBitmap(bmp, maxOf(1, (w * tf).toInt()), maxOf(1, (h * tf).toInt()), true) else bmp
        if (thumb !== bmp) bmp.recycle()
        val grey = Ocr.turn(Ocr.fromArgb(px, w, h), quartersForExif(exifOrientation(uri)))
        return grey to thumb
    }

    private fun open(uri: Uri): InputStream? = try { contentResolver.openInputStream(uri) } catch (e: Exception) { null }

    /** The photo's EXIF orientation, read through android.media.ExifInterface(InputStream) (Android 7 and later); 1 when unknown. */
    private fun exifOrientation(uri: Uri): Int = try {
        open(uri)?.use { s ->
            val cls = Class.forName("android.media.ExifInterface")
            val exif = cls.getConstructor(InputStream::class.java).newInstance(s)
            cls.getMethod("getAttributeInt", String::class.java, Int::class.javaPrimitiveType).invoke(exif, "Orientation", 1) as Int
        } ?: 1
    } catch (e: Exception) { 1 }

    // ----- camera -----

    private fun toggleCamera() { if (cameraOn) stopCamera() else startCamera() }

    private fun startCamera() {
        if (!onScreen) return
        if (!hasPermission(Permissions.CAMERA)) {
            refused.visibility = View.VISIBLE
            requestPermission(Permissions.CAMERA) { ok -> if (ok) startCamera() }
            return
        }
        refused.visibility = View.GONE
        camBox.visibility = View.VISIBLE
        if (cam.open()) {
            cameraOn = true
            torchBtn.isEnabled = cam.hasTorch
            torchBtn.text = "Light on"
            status.text = "Hold the phone level over the text, tap the picture to focus, then press Read this."
        }
    }

    private fun stopCamera() {
        cam.release()
        cameraOn = false
        grabFrame = false
        camBox.visibility = View.GONE
        torchBtn.text = "Light on"
    }

    private fun toggleTorch() {
        if (!cam.isOpen) return
        if (!cam.torch(!cam.torchOn)) { Toast.makeText(this, "The light could not be switched on.", Toast.LENGTH_SHORT).show(); return }
        torchBtn.text = if (cam.torchOn) "Light off" else "Light on"
    }

    private fun onFrame(data: ByteArray, w: Int, h: Int) {
        if (!grabFrame || busy || w <= 0 || h <= 0 || data.size < w * h) { cam.giveBack(data); return }
        grabFrame = false
        // NV21: the first width x height bytes are the brightness, which is the grey picture.
        val grey = GreyImage(w, h, data.copyOf(w * h))
        val quarters = cam.turn / 90
        cam.giveBack(data)
        preview.visibility = View.GONE
        status.text = "Reading…"
        runWork { readNow(Ocr.turn(grey, quarters)) }
    }

    // ----- reading -----

    private fun runWork(job: () -> Unit) {
        if (busy) return
        if (worker == null) HandlerThread("reader").also { it.start(); worker = it; work = Handler(it.looper) }
        busy = true
        if (work?.post(job) != true) busy = false
    }

    /** Runs on the worker thread. */
    private fun readNow(grey: GreyImage) {
        val result = try { Ocr.read(grey) } catch (e: OutOfMemoryError) { null } catch (e: Exception) { null }
        ui.post {
            busy = false
            if (isFinishing) return@post
            lastImage = grey
            turnBtn.visibility = View.VISIBLE
            if (result == null) { status.text = "The photo was too large to read on this phone. Try a smaller one."; return@post }
            status.text = readingSummary(result)
            if (result.text.isNotEmpty()) {
                output.setText(result.text)
                store().edit().putString("text", result.text).apply()
            }
        }
    }

    private fun turnAndRead() {
        val g = lastImage ?: return
        status.text = "Turning and reading again…"
        runWork { readNow(Ocr.turn(g, 1)) }
    }

    // ----- the text -----

    private fun copy() {
        val t = output.text.toString()
        if (t.isBlank()) { Toast.makeText(this, "Nothing to copy yet.", Toast.LENGTH_SHORT).show(); return }
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("Scanned text", t))
        Toast.makeText(this, "Copied", Toast.LENGTH_SHORT).show()
    }

    private fun share() {
        val t = output.text.toString()
        if (t.isBlank()) { Toast.makeText(this, "Nothing to share yet.", Toast.LENGTH_SHORT).show(); return }
        val i = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, t)
        try { startActivity(Intent.createChooser(i, "Share the text with")) } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "No app to share with was found.", Toast.LENGTH_SHORT).show()
        }
    }

    private fun tidyBelow() {
        val t = output.text.toString()
        if (t.isBlank()) { Toast.makeText(this, "Read a photo first, or type some text.", Toast.LENGTH_SHORT).show(); return }
        setField("text", t)
        Toast.makeText(this, "Copied into the tidy-up form below", Toast.LENGTH_SHORT).show()
    }

    override fun onPause() {
        if (!resetting) store().edit().putString("text", output.text.toString()).apply()
        super.onPause()
        stopCamera()
        worker?.quit()
        worker = null; work = null
        busy = false
    }

    override fun onReset() {
        cam.release()
        worker?.quit()
        worker = null; work = null
        store().edit().clear().apply()
    }

    private companion object { const val PICK = 4101 }
}
