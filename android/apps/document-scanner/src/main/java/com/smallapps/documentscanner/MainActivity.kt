package com.smallapps.documentscanner

import android.app.Activity
import android.app.AlertDialog
import android.content.ContentValues
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.BitmapRegionDecoder
import android.graphics.Matrix
import android.graphics.Rect
import android.media.ExifInterface
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.InputError
import com.smallapps.common.Num
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity
import java.io.File
import java.io.FileOutputStream
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private val ui = Handler(Looper.getMainLooper())
    private var alive = true
    private var asked = false
    private var busy = false
    private lateinit var cam: DocCamera
    private lateinit var corners: CornerView
    private lateinit var status: TextView
    private lateinit var refused: LinearLayout
    private lateinit var cameraRow: LinearLayout
    private lateinit var editRows: LinearLayout
    private lateinit var lightBtn: Button
    private lateinit var pageHeader: TextView
    private lateinit var pageList: LinearLayout
    private lateinit var saveRow: LinearLayout
    private lateinit var shareBtn: Button

    // The photo being cut: its file's size, how far it is turned to stand upright, and the shown (smaller) copy.
    private var fileW = 0
    private var fileH = 0
    private var fileTurn = 0
    private var shown: Bitmap? = null

    private fun pagesDir() = File(filesDir, "pages").apply { mkdirs() }
    private fun pendingFile() = File(filesDir, "pending.jpg")
    private fun pages() = PageOrder.decode(store().getString("order", "")).filter { File(pagesDir(), it).isFile }
    private fun savePages(p: List<String>) = store().edit().putString("order", PageOrder.encode(p)).apply()

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        status = text("Lay the page on a darker surface, fill most of the picture with it, then press Capture.", 14f, muted)
        box.addView(status)
        cam = DocCamera(this) { msg -> say(msg) }
        cam.maxHeight = dp(440)
        box.addView(cam.view, LinearLayout.LayoutParams(MATCH_PARENT, dp(320)).apply { gravity = Gravity.CENTER_HORIZONTAL; topMargin = dp(6) })
        corners = CornerView(this).apply { maxHeightPx = dp(480); brandColor = brand; visibility = View.GONE }
        corners.onChanged = { saveCorners() }
        box.addView(corners, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })

        cameraRow = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val r1 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        r1.addView(compactButton("Capture") { capture() }.apply { textSize = 18f; minHeight = dp(56) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 2f))
        lightBtn = compactButton("Light on") { toggleLight() }
        r1.addView(lightBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        cameraRow.addView(r1)
        val r2 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        r2.addView(compactButton("Import photo") { importPhoto() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        r2.addView(compactButton("Use this camera below") { useCamera() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        cameraRow.addView(r2)
        box.addView(cameraRow, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        editRows = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
        val e1 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        e1.addView(compactButton("Use this page") { usePage() }.apply { textSize = 17f; minHeight = dp(52) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 2f))
        e1.addView(compactButton("Retake") { if (!busy) dropPending() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        editRows.addView(e1)
        val e2 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        e2.addView(compactButton("Find edges again") { detect() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        e2.addView(compactButton("Whole photo") { wholePhoto() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        editRows.addView(e2)
        box.addView(editRows, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        refused = permissionNotice("Capture needs ${Permissions.describe(Permissions.CAMERA)}. Pictures stay on this phone. " +
            "Import photo and the calculator below work without it.") { requestPermission(Permissions.CAMERA) { begin() } }
        box.addView(refused)

        pageHeader = text("", 13f, muted, bold = true).apply { setPadding(0, dp(14), 0, dp(4)) }
        box.addView(pageHeader)
        pageList = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        box.addView(pageList)
        saveRow = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val s1 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        s1.addView(compactButton("Save PDF") { savePdf(toChosenPlace = false) }.apply { minHeight = dp(52) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        s1.addView(compactButton("Save a copy to…") { savePdf(toChosenPlace = true) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        saveRow.addView(s1)
        val s2 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        shareBtn = compactButton("Share last PDF") { share() }
        s2.addView(shareBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        s2.addView(compactButton("Clear all pages") { clearAll() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        saveRow.addView(s2)
        box.addView(saveRow)
        showPages()
        if (pendingFile().isFile) openPending()
        return box
    }

    private fun say(s: String) { status.text = s }
    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_LONG).show()

    /** Runs [work] off the main thread and hands its result (or a friendly message) back on it. */
    private fun <T> background(working: String, work: () -> T, done: (T) -> Unit) {
        if (busy) { toast("Please wait: the last step is still working."); return }
        busy = true; say(working)
        Thread {
            val r: Any? = try { work() } catch (e: InputError) { e } catch (e: OutOfMemoryError) {
                InputError("The phone ran out of memory for this picture. Close other apps and try again.")
            } catch (e: Exception) { InputError("That did not work: ${e.message ?: "unknown problem"}.") }
            ui.post {
                busy = false
                if (!alive) return@post
                @Suppress("UNCHECKED_CAST")
                if (r is InputError) say(r.message ?: "That did not work.") else done(r as T)
            }
        }.start()
    }

    // ----- Camera -----

    private fun begin() {
        if (!onScreen || corners.visibility == View.VISIBLE || pendingFile().isFile) return
        if (!hasPermission(Permissions.CAMERA)) {
            refused.visibility = View.VISIBLE
            if (!asked) { asked = true; requestPermission(Permissions.CAMERA) { begin() } }
            return
        }
        refused.visibility = View.GONE
        if (cam.open()) {
            cam.restart()
            lightBtn.isEnabled = cam.hasTorch
            lightBtn.text = "Light on"
        }
    }

    private fun toggleLight() {
        if (!cam.isOpen) return
        if (!cam.torch(!cam.torchOn)) { toast("The light could not be switched on."); return }
        lightBtn.text = if (cam.torchOn) "Light off" else "Light on"
    }

    private fun useCamera() {
        if (!cam.isOpen || cam.pictureWidth <= 0) { toast("Allow the camera first."); return }
        setField("camera", Num.fmtSmart(Num.round(cam.pictureWidth.toDouble() * cam.pictureHeight / 1e6, 1)))
        toast("Camera pictures here are ${cam.pictureWidth} × ${cam.pictureHeight}.")
    }

    private fun capture() {
        if (busy) return
        if (!cam.isOpen) { begin(); if (!cam.isOpen) return }
        if (pages().size >= MAX_PAGES) { say("A PDF here holds at most $MAX_PAGES pages. Save this one and clear the pages first."); return }
        if (!cam.isPreviewing) { cam.restart(); say("The camera is ready again. Press Capture."); return }
        say("Hold still…")
        cam.take { jpeg ->
            background("Finding the page…", {
                FileOutputStream(pendingFile()).use { it.write(jpeg) }
                store().edit().remove("corners").apply()
            }) { openPending() }
        }
    }

    private fun importPhoto() {
        if (busy) return
        val pick = Intent(Intent.ACTION_GET_CONTENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE)
        try { startActivityForResult(pick, PICK_PHOTO) } catch (e: Exception) { toast("No app on this phone can pick a photo.") }
    }

    // ----- Cutting out the page -----

    private fun exifTurn(f: File): Int = try {
        when (ExifInterface(f.path).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)) {
            ExifInterface.ORIENTATION_ROTATE_90 -> 90
            ExifInterface.ORIENTATION_ROTATE_180 -> 180
            ExifInterface.ORIENTATION_ROTATE_270 -> 270
            else -> 0
        }
    } catch (e: Exception) { 0 }

    private fun turned(b: Bitmap, deg: Int): Bitmap {
        if (deg == 0) return b
        val t = Bitmap.createBitmap(b, 0, 0, b.width, b.height, Matrix().apply { postRotate(deg.toFloat()) }, true)
        if (t !== b) b.recycle()
        return t
    }

    /** Opens the photo waiting to be cut (it survives the screen turning): shows it and finds the page's corners. */
    private fun openPending() {
        val f = pendingFile()
        class Loaded(val w: Int, val h: Int, val turn: Int, val shown: Bitmap)
        background("Opening the photo…", {
            try {
                val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeFile(f.path, o)
                if (o.outWidth <= 0 || o.outHeight <= 0) throw InputError("That photo could not be read. Try another one.")
                val small = BitmapFactory.decodeFile(f.path, BitmapFactory.Options().apply { inSampleSize = Pixels.sampleSize(o.outWidth, o.outHeight, 1400) })
                    ?: throw InputError("That photo could not be read. Try another one.")
                val t = exifTurn(f)
                Loaded(o.outWidth, o.outHeight, t, turned(small, t))
            } catch (e: Throwable) {
                // An unreadable photo is dropped, so the camera can open again.
                f.delete(); ui.post { if (alive) begin() }; throw e
            }
        }) { l ->
            fileW = l.w; fileH = l.h; fileTurn = l.turn
            shown?.recycle(); shown = l.shown
            cam.release(); lightBtn.text = "Light on"
            cam.view.visibility = View.GONE; cameraRow.visibility = View.GONE
            corners.bitmap = l.shown; corners.visibility = View.VISIBLE; editRows.visibility = View.VISIBLE
            val saved = store().getString("corners", null)?.split(',')?.mapNotNull { it.toDoubleOrNull() }
            if (saved != null && saved.size == 8 && saved.all { it in 0.0..1.0 }) {
                corners.corners = MutableList(4) { Pt(saved[2 * it] * l.shown.width, saved[2 * it + 1] * l.shown.height) }
                say("Drag the round handles onto the page's corners if needed, then press Use this page.")
            } else detect()
        }
    }

    private fun detect() {
        val b = shown ?: return
        background("Finding the page…", {
            val s = 360.0 / max(b.width, b.height)
            val w = max(8, (b.width * s).roundToInt()); val h = max(8, (b.height * s).roundToInt())
            val small = Bitmap.createScaledBitmap(b, w, h, true)
            val px = IntArray(w * h); small.getPixels(px, 0, w, 0, 0, w, h)
            if (small !== b) small.recycle()
            val q = Pixels.findPage(Pixels.greyOf(px), w, h)
            q?.map { Pt(it.x * b.width / w, it.y * b.height / h) }
        }) { q ->
            if (q != null) {
                corners.corners = q.toMutableList()
                say("Page found. Check the corners (drag a handle to move it), then press Use this page.")
            } else {
                corners.corners = Pixels.defaultCorners(b.width.toDouble(), b.height.toDouble()).toMutableList()
                say("The page's edges could not be found (a light page on a darker surface works best). Drag the four handles onto its corners.")
            }
            saveCorners()
        }
    }

    private fun wholePhoto() {
        val b = shown ?: return
        corners.corners = mutableListOf(Pt(0.0, 0.0), Pt(b.width.toDouble(), 0.0), Pt(b.width.toDouble(), b.height.toDouble()), Pt(0.0, b.height.toDouble()))
        saveCorners()
    }

    private fun saveCorners() {
        val b = shown ?: return
        if (corners.corners.size != 4) return
        store().edit().putString("corners", corners.corners.joinToString(",") { "${it.x / b.width},${it.y / b.height}" }).apply()
    }

    private fun dropPending() {
        pendingFile().delete()
        store().edit().remove("corners").apply()
        corners.visibility = View.GONE; editRows.visibility = View.GONE
        corners.bitmap = null; shown?.recycle(); shown = null
        cam.view.visibility = View.VISIBLE; cameraRow.visibility = View.VISIBLE
        say("Lay the page on a darker surface, fill most of the picture with it, then press Capture.")
        begin()
    }

    /** Cuts the page out at full size, flattens it, applies the chosen colour mode and adds it to the list. */
    private fun usePage() {
        val b = shown ?: return
        val q = Geometry.order(corners.corners)
        if (!Geometry.isConvex(q) || Geometry.area(q) < b.width * b.height * 0.01) {
            say("The four corners must make a page shape, with no corner pushed inward. Drag them onto the page's corners.")
            return
        }
        val mode = currentValues()["mode"] ?: MODE_COLOUR
        val path = pendingFile().path
        val w = fileW; val h = fileH; val t = fileTurn
        val uprightW = if (t == 90 || t == 270) h else w
        background("Flattening the page…", {
            // Corners from the shown copy to the upright full-size photo, then back into the file's own pixels.
            val k = uprightW.toDouble() / b.width
            val inFile = q.map { Geometry.unturn(Pt(it.x * k, it.y * k), w.toDouble(), h.toDouble(), t) }
            val l = max(0, inFile.minOf { it.x }.toInt() - 2); val tp = max(0, inFile.minOf { it.y }.toInt() - 2)
            val r = min(w, inFile.maxOf { it.x }.toInt() + 3); val bt = min(h, inFile.maxOf { it.y }.toInt() + 3)
            if (r - l < 8 || bt - tp < 8) throw InputError("The marked page is too small. Drag the corners further apart.")
            val sample = Pixels.sampleSize(r - l, bt - tp, 3200)
            val dec = BitmapRegionDecoder.newInstance(path, false) ?: throw InputError("That photo could not be read.")
            val region = try { dec.decodeRegion(Rect(l, tp, r, bt), BitmapFactory.Options().apply { inSampleSize = sample }) } finally { dec.recycle() }
                ?: throw InputError("That photo could not be read.")
            val rw = region.width; val rh = region.height
            val src = IntArray(rw * rh); region.getPixels(src, 0, rw, 0, 0, rw, rh); region.recycle()
            val sx = rw.toDouble() / (r - l); val sy = rh.toDouble() / (bt - tp)
            val inRegion = inFile.map { Pt((it.x - l) * sx, (it.y - tp) * sy) }
            val (dw, dh) = Geometry.flatSize(inRegion)
            val out = Pixels.warp(src, rw, rh, inRegion, dw, dh)
            when (mode) { MODE_GREY -> Pixels.toGrey(out); MODE_BW -> Pixels.toBlackWhite(out, dw, dh) }
            val page = Bitmap.createBitmap(out, dw, dh, Bitmap.Config.ARGB_8888)
            val name = "p" + System.currentTimeMillis() + ".jpg"
            FileOutputStream(File(pagesDir(), name)).use { page.compress(Bitmap.CompressFormat.JPEG, if (mode == MODE_BW) 80 else 85, it) }
            page.recycle()
            name
        }) { name ->
            savePages(pages() + name)
            dropPending()
            say("Page ${pages().size} added. Capture the next page, or Save PDF.")
            showPages()
        }
    }

    // ----- The page list -----

    private fun showPages() {
        val list = pages()
        val paper = try { Paper.of(currentValues()["paper"]) } catch (e: InputError) { Paper.A4 }
        pageList.removeAllViews()
        pageHeader.text = if (list.isEmpty()) "PAGES: none yet" else "PAGES: ${list.size} (they go into the PDF in this order)"
        saveRow.visibility = if (list.isEmpty()) View.GONE else View.VISIBLE
        shareBtn.isEnabled = store().getString("lastPdf", null) != null
        list.forEachIndexed { i, name ->
            val f = File(pagesDir(), name)
            val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeFile(f.path, o)
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, dp(6), 0, dp(6)); setGravity(Gravity.CENTER_VERTICAL) }
            val thumb = ImageView(this).apply {
                scaleType = ImageView.ScaleType.FIT_CENTER
                val sm = BitmapFactory.decodeFile(f.path, BitmapFactory.Options().apply { inSampleSize = Pixels.sampleSize(max(1, o.outWidth), max(1, o.outHeight), dp(64)) })
                if (sm != null) setImageBitmap(sm)
                background = rounded(bg)
            }
            row.addView(thumb, LinearLayout.LayoutParams(dp(56), dp(72)))
            val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(10), 0, 0, 0) }
            val dpi = if (o.outWidth > 0) " · about ${Num.fmt(pageDpi(o.outWidth, o.outHeight, paper), 0)} dpi on ${paper.label.substringBefore(" (")}" else ""
            col.addView(text("Page ${i + 1}  ·  ${o.outWidth} × ${o.outHeight} px$dpi", 14f, ink))
            val btns = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            btns.addView(compactButton("Up") { move(i, -1) }.apply { isEnabled = i > 0 }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            btns.addView(compactButton("Down") { move(i, 1) }.apply { isEnabled = i < list.size - 1 }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            btns.addView(compactButton("Turn") { turnPage(name) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            btns.addView(compactButton("Delete") { deletePage(i, name) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            col.addView(btns, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
            row.addView(col, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            pageList.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
    }

    private fun move(i: Int, by: Int) { if (busy) return; savePages(PageOrder.move(pages(), i, by)); showPages() }

    private fun turnPage(name: String) {
        val f = File(pagesDir(), name)
        background("Turning the page…", {
            val b = BitmapFactory.decodeFile(f.path) ?: throw InputError("That page could not be read.")
            val t = turned(b, 90)
            FileOutputStream(f).use { t.compress(Bitmap.CompressFormat.JPEG, 88, it) }
            t.recycle()
        }) { say("Page turned a quarter to the right."); showPages() }
    }

    private fun deletePage(i: Int, name: String) {
        if (busy) return
        AlertDialog.Builder(this).setTitle("Delete page ${i + 1}?").setMessage("It will be removed from the list. A PDF you already saved keeps it.")
            .setPositiveButton("Delete") { _, _ -> File(pagesDir(), name).delete(); savePages(PageOrder.remove(pages(), i)); showPages() }
            .setNegativeButton("Keep", null).show()
    }

    private fun clearAll() {
        if (busy) return
        AlertDialog.Builder(this).setTitle("Clear all pages?").setMessage("Start a new document. PDFs you already saved are kept.")
            .setPositiveButton("Clear") { _, _ ->
                pages().forEach { File(pagesDir(), it).delete() }
                pagesDir().listFiles()?.forEach { it.delete() }
                savePages(emptyList()); showPages(); say("Pages cleared. Capture the first page of the next document.")
            }
            .setNegativeButton("Keep", null).show()
    }

    // ----- Saving the PDF -----

    private fun stamp() = SimpleDateFormat("yyyyMMddHHmmss", Locale.US).format(Date())

    private fun buildPdf(created: String): ByteArray {
        val v = currentValues()
        val paper = try { Paper.of(v["paper"]) } catch (e: InputError) { Paper.A4 }
        val margin = try { Num.parse(v["margin"], "the margin", min = 0.0, max = 25.0) } catch (e: InputError) {
            throw InputError("Fix the margin in the form below first (0 to 25 mm).")
        } * 72 / 25.4
        val list = pages()
        if (list.isEmpty()) throw InputError("Scan at least one page first.")
        val pdfPages = list.map { name ->
            val jpeg = File(pagesDir(), name).readBytes()
            val info = PdfWriter.jpegInfo(jpeg) ?: throw InputError("A page could not be read. Delete it and scan it again.")
            val (pw, ph) = PdfWriter.pageSize(paper, info.width, info.height)
            PdfImagePage(jpeg, pw, ph, margin)
        }
        return PdfWriter.build(pdfPages, v["title"].orEmpty().trim().ifEmpty { "Scan" }, created)
    }

    private fun pdfName(created: String) = PdfWriter.fileName(currentValues()["title"].orEmpty(), created)

    private fun savePdf(toChosenPlace: Boolean) {
        if (busy || pages().isEmpty()) return
        val created = stamp()
        if (toChosenPlace) {
            store().edit().putString("copyStamp", created).apply()
            val pick = Intent("android.intent.action.CREATE_DOCUMENT").addCategory(Intent.CATEGORY_OPENABLE)
                .setType("application/pdf").putExtra(Intent.EXTRA_TITLE, pdfName(created))
            try { startActivityForResult(pick, SAVE_COPY) } catch (e: Exception) { toast("This phone has no file picker to choose a folder.") }
            return
        }
        background("Writing the PDF…", {
            val bytes = buildPdf(created)
            val name = pdfName(created)
            if (Build.VERSION.SDK_INT >= 29) {
                val uri = saveToDocuments(bytes, name) ?: throw InputError("The PDF could not be saved in Documents. Try Save a copy to….")
                Triple(uri.toString(), "Saved in Documents/Scans as $name (${Num.fmt(bytes.size / 1024.0, 0)} KB).", bytes.size)
            } else {
                // Android 9 and older let an app write to the shared Documents folder only with a storage permission,
                // which this app does not ask for; the PDF goes to the app's own folder, and Save a copy to… can put it anywhere.
                val dir = getExternalFilesDir("Documents") ?: File(filesDir, "pdf")
                dir.mkdirs()
                val f = File(dir, name)
                FileOutputStream(f).use { it.write(bytes) }
                Triple(null, "Saved as ${f.path}. On this Android version use Save a copy to… to put it in Downloads or Drive.", bytes.size)
            }
        }) { (uri, msg, _) ->
            if (uri != null) store().edit().putString("lastPdf", uri).apply()
            say(msg); showPages()
        }
    }

    /** Android 10+: a new file in Documents/Scans through MediaStore, which needs no storage permission. */
    private fun saveToDocuments(bytes: ByteArray, name: String): Uri? {
        val values = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, name)
            put(MediaStore.MediaColumns.MIME_TYPE, "application/pdf")
            put("relative_path", "Documents/Scans") // MediaStore.MediaColumns.RELATIVE_PATH (Android 10)
            put("is_pending", 1)                    // MediaStore.MediaColumns.IS_PENDING (Android 10)
        }
        val uri = contentResolver.insert(MediaStore.Files.getContentUri("external"), values) ?: return null
        try {
            val out = contentResolver.openOutputStream(uri) ?: throw IllegalStateException("no stream")
            out.use { it.write(bytes) }
            contentResolver.update(uri, ContentValues().apply { put("is_pending", 0) }, null, null)
        } catch (e: Exception) {
            try { contentResolver.delete(uri, null, null) } catch (x: Exception) { }
            return null
        }
        return uri
    }

    private fun share() {
        val u = store().getString("lastPdf", null) ?: run { toast("Save a PDF first."); return }
        val send = Intent(Intent.ACTION_SEND).setType("application/pdf").putExtra(Intent.EXTRA_STREAM, Uri.parse(u))
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        try { startActivity(Intent.createChooser(send, "Share PDF")) } catch (e: Exception) { toast("No app on this phone can receive a PDF.") }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val uri = data?.data
        if (resultCode != Activity.RESULT_OK || uri == null) return
        when (requestCode) {
            PICK_PHOTO -> background("Opening the photo…", {
                val input = contentResolver.openInputStream(uri) ?: throw InputError("That photo could not be opened.")
                var size = 0L
                FileOutputStream(pendingFile()).use { o -> input.use { i ->
                    val buf = ByteArray(64 * 1024)
                    while (true) { val n = i.read(buf); if (n < 0) break; size += n; if (size > 60L * 1024 * 1024) throw InputError("That file is too large for a photo (over 60 MB)."); o.write(buf, 0, n) }
                } }
                store().edit().remove("corners").apply()
            }) { openPending() }
            SAVE_COPY -> {
                val created = store().getString("copyStamp", null) ?: stamp()
                background("Writing the PDF…", {
                    val bytes = buildPdf(created)
                    (contentResolver.openOutputStream(uri) ?: throw InputError("That place could not be written to.")).use { it.write(bytes) }
                    bytes.size
                }) { n -> store().edit().putString("lastPdf", uri.toString()).apply(); say("PDF saved where you chose (${Num.fmt(n / 1024.0, 0)} KB)."); showPages() }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        begin()
    }

    override fun onPause() {
        super.onPause()
        // The camera (and its light) is let go whenever the app leaves the screen.
        cam.release()
        lightBtn.text = "Light on"
    }

    override fun onDestroy() {
        alive = false
        shown?.recycle(); shown = null
        super.onDestroy()
    }

    override fun onReset() {
        // Reset clears the form only; scanned pages and a photo being cut stay.
        cam.release()
    }

    private companion object {
        const val PICK_PHOTO = 41
        const val SAVE_COPY = 42
    }
}
