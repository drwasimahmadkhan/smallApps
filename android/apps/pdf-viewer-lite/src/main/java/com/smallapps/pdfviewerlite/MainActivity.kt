package com.smallapps.pdfviewerlite

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Rect
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.InputError
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity
import java.io.IOException
import java.io.InputStream
import java.lang.reflect.InvocationTargetException

class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private val ui = Handler(Looper.getMainLooper())
    private val lock = Object()
    private var alive = true
    private lateinit var docTitle: TextView
    private lateinit var status: TextView
    private lateinit var scroller: HorizontalScrollView
    private lateinit var pageView: PageView
    private lateinit var pageText: TextView
    private lateinit var zoomText: TextView
    private lateinit var jumpBox: EditText
    private lateinit var controls: LinearLayout
    private lateinit var recentBox: LinearLayout

    // The open document. PdfRenderer (Android 5+) is reached by reflection, so this screen still compiles
    // against the old API stubs of the local check. Only the worker thread renders, inside [lock].
    private var pfd: ParcelFileDescriptor? = null
    private var renderer: Any? = null
    private var docUri: String? = null
    private var count = 0
    private var page = 0
    private var zoom = 1.0
    private var shown: Bitmap? = null
    @Volatile private var renderId = 0
    private var opening = false

    private fun recents() = Recents.decode(store().getString("recent", ""))
    private fun saveRecents(l: List<Recent>) = store().edit().putString("recent", Recents.encode(l)).apply()

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val top = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        top.addView(compactButton("Open PDF") { pick() }.apply { textSize = 17f; minHeight = dp(52) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        top.addView(compactButton("Close") { closeDoc(forget = true) }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
        box.addView(top, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        docTitle = text("No document open", 16f, ink, bold = true).apply { setPadding(0, dp(8), 0, 0) }
        box.addView(docTitle)
        status = text("Open a PDF from your phone, Downloads, WhatsApp documents or Drive. Nothing is uploaded: pages are drawn on the phone.", 14f, muted)
        box.addView(status)

        pageView = PageView(this)
        pageView.onZoom = { f -> setZoom(Viewer.clampZoom(zoom * f)) }
        pageView.onTap = { d -> go(page + d) }
        scroller = HorizontalScrollView(this).apply { addView(pageView); setBackgroundColor(Color.parseColor("#E4E7EF")) }
        box.addView(scroller, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })

        controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
        val nav = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setGravity(Gravity.CENTER_VERTICAL) }
        nav.addView(compactButton("‹ Back") { go(page - 1) }.apply { minHeight = dp(52) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        pageText = text("", 15f, brand, bold = true).apply { gravity = Gravity.CENTER }
        nav.addView(pageText, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        nav.addView(compactButton("Next ›") { go(page + 1) }.apply { minHeight = dp(52) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        controls.addView(nav)
        val zoomRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setGravity(Gravity.CENTER_VERTICAL) }
        zoomRow.addView(compactButton("−") { setZoom(Viewer.nextZoom(zoom, false)) }.apply { textSize = 20f }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        zoomText = text("100%", 15f, ink, bold = true).apply { gravity = Gravity.CENTER }
        zoomRow.addView(zoomText, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        zoomRow.addView(compactButton("+") { setZoom(Viewer.nextZoom(zoom, true)) }.apply { textSize = 20f }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        controls.addView(zoomRow)
        val jumpRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setGravity(Gravity.CENTER_VERTICAL) }
        jumpBox = EditText(this).apply {
            hint = "Page no."
            inputType = InputType.TYPE_CLASS_NUMBER
            imeOptions = EditorInfo.IME_ACTION_GO
            setOnEditorActionListener { _, _, _ -> jump(); true }
        }
        jumpRow.addView(jumpBox, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        jumpRow.addView(compactButton("Go to page") { jump() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        controls.addView(jumpRow)
        controls.addView(compactButton("Use this PDF in the reading plan below") { usePlan() },
            LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        controls.addView(text("Tap the left or right side of the page to turn it. Pinch or use − + to zoom.", 12f, muted))
        box.addView(controls, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        box.addView(text("RECENT", 12f, muted, bold = true).apply { setPadding(0, dp(14), 0, dp(2)) })
        recentBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        box.addView(recentBox)
        showRecents()
        return box
    }

    private fun say(s: String, bad: Boolean = false) { status.text = s; status.setTextColor(if (bad) err else muted) }

    private fun showRecents() {
        recentBox.removeAllViews()
        val list = recents()
        if (list.isEmpty()) { recentBox.addView(text("Documents you open are listed here, with the page you were on.", 13f, muted)); return }
        list.forEach { r ->
            val saved = store().getInt("page|" + r.uri, -1)
            val label = r.name + if (saved >= 0) "  ·  page ${saved + 1}" else ""
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setGravity(Gravity.CENTER_VERTICAL) }
            row.addView(Button(this).apply {
                text = label; setAllCaps(false); gravity = Gravity.START or Gravity.CENTER_VERTICAL
                setOnClickListener { openDoc(Uri.parse(r.uri), r.name) }
            }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            row.addView(compactButton("✕") { saveRecents(Recents.remove(recents(), r.uri)); showRecents() }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
            recentBox.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
    }

    // FLAG_PERSISTABLE is Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION (API 19), written as its value so the file
    // compiles against the API 16 stubs; lint cannot tell it is one of the allowed flags.
    @SuppressLint("WrongConstant")
    private fun pick() {
        if (Build.VERSION.SDK_INT < 21) { say("Showing PDFs needs Android 5 or newer.", bad = true); return }
        val open = Intent("android.intent.action.OPEN_DOCUMENT").addCategory(Intent.CATEGORY_OPENABLE).setType("application/pdf")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or FLAG_PERSISTABLE)
        try { startActivityForResult(open, OPEN_PDF) } catch (e: Exception) { say("This phone has no file picker to choose a PDF.", bad = true) }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val uri = data?.data
        if (requestCode != OPEN_PDF || resultCode != Activity.RESULT_OK || uri == null) return
        // Keep the right to read it after the phone restarts, so Recent can open it again (Android 4.4+, by reflection).
        try {
            contentResolver.javaClass.getMethod("takePersistableUriPermission", Uri::class.java, Int::class.javaPrimitiveType)
                .invoke(contentResolver, uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
        } catch (e: Exception) { }
        openDoc(uri, displayName(uri))
    }

    private fun displayName(uri: Uri): String = try {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) c.getString(0) else null
        } ?: "PDF"
    } catch (e: Exception) { "PDF" }

    private fun size(uri: Uri): Long = try {
        contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { c ->
            if (c.moveToFirst() && !c.isNull(0)) c.getLong(0) else -1L
        } ?: -1L
    } catch (e: Exception) { -1L }

    /** The bytes the facts are read from: the whole file up to 8 MB, else its first and last 4 MB. */
    private fun sampleBytes(uri: Uri): ByteArray {
        val total = size(uri)
        val (head, tail) = if (total > 0) PdfInfo.sample(total) else (8L * 1024 * 1024) to 0L
        (contentResolver.openInputStream(uri) ?: throw IOException("no stream")).use { input ->
            val out = java.io.ByteArrayOutputStream()
            copy(input, out, head)
            if (tail > 0) {
                var skip = total - head - tail
                while (skip > 0) { val n = input.skip(skip); if (n <= 0) break; skip -= n }
                copy(input, out, tail)
            }
            return out.toByteArray()
        }
    }

    private fun copy(input: InputStream, out: java.io.ByteArrayOutputStream, limit: Long) {
        val buf = ByteArray(64 * 1024); var left = limit
        while (left > 0) { val n = input.read(buf, 0, minOf(buf.size.toLong(), left).toInt()); if (n < 0) break; out.write(buf, 0, n); left -= n }
    }

    private fun rendererClass() = Class.forName("android.graphics.pdf.PdfRenderer")

    private fun openDoc(uri: Uri, name: String) {
        if (Build.VERSION.SDK_INT < 21) { say("Showing PDFs needs Android 5 or newer.", bad = true); return }
        closeDoc(forget = false)
        say("Opening…")
        val id = ++renderId
        opening = true
        Thread {
            var message: String? = null
            var facts: PdfFacts? = null
            var pages = 0
            try {
                facts = try { PdfInfo.read(sampleBytes(uri)) } catch (e: InputError) { throw e } catch (e: SecurityException) { throw e } catch (e: Exception) { null }
                if (facts?.encrypted == true) throw InputError(LOCKED)
                synchronized(lock) {
                    if (id != renderId) return@Thread
                    val fd = contentResolver.openFileDescriptor(uri, "r") ?: throw IOException("no file")
                    val r = try { rendererClass().getConstructor(ParcelFileDescriptor::class.java).newInstance(fd) } catch (e: InvocationTargetException) {
                        try { fd.close() } catch (x: Exception) { }
                        throw e.targetException ?: e
                    }
                    pages = r.javaClass.getMethod("getPageCount").invoke(r) as Int
                    if (id != renderId) {
                        // The app was left (or another document chosen) meanwhile: let this one go at once.
                        try { r.javaClass.getMethod("close").invoke(r) } catch (x: Exception) { }
                        try { fd.close() } catch (x: Exception) { }
                        return@Thread
                    }
                    pfd = fd; renderer = r
                }
            } catch (e: InputError) { message = e.message }
            catch (e: SecurityException) { message = if (e.message?.contains("ermission") == true) GONE else LOCKED }
            catch (e: java.io.FileNotFoundException) { message = GONE }
            catch (e: ClassNotFoundException) { message = "This phone's Android has no built-in PDF engine." }
            catch (e: IOException) { message = "This file could not be opened as a PDF: it may be damaged or not really a PDF." }
            catch (e: OutOfMemoryError) { message = "This PDF is too large for the phone's memory." }
            catch (e: Exception) { message = "This PDF could not be opened (${e.javaClass.simpleName})." }
            ui.post {
                if (id == renderId) opening = false
                if (!alive || id != renderId) return@post
                if (message != null) {
                    say(message!!, bad = true)
                    if (message == GONE) { saveRecents(Recents.remove(recents(), uri.toString())); showRecents() }
                    return@post
                }
                if (pages <= 0) { closeDoc(forget = false); say("This PDF has no pages.", bad = true); return@post }
                docUri = uri.toString()
                count = pages
                val title = facts?.title
                docTitle.text = if (title != null && title != name) "$name — $title" else name
                say("PDF ${facts?.version ?: ""} · $pages page${if (pages == 1) "" else "s"}" +
                    if (facts?.complete == false) " · the file seems cut short (an unfinished download?), so some pages may be missing." else "")
                saveRecents(Recents.add(recents(), Recent(uri.toString(), name)))
                store().edit().putString("doc", uri.toString()).putString("docName", name).apply()
                page = Recents.startPage(store().getInt("page|" + uri, 0), pages)
                controls.visibility = View.VISIBLE
                showRecents()
                render()
            }
        }.start()
    }

    private fun closeDoc(forget: Boolean) {
        renderId++
        opening = false   // an open still under way gives up (it sees the new renderId)
        synchronized(lock) {
            try { renderer?.let { it.javaClass.getMethod("close").invoke(it) } } catch (e: Exception) { }
            try { pfd?.close() } catch (e: Exception) { }
            renderer = null; pfd = null
        }
        if (forget) {
            store().edit().remove("doc").remove("docName").apply()
            docUri = null; count = 0
            docTitle.text = "No document open"; controls.visibility = View.GONE
            pageView.bitmap = null; shown?.recycle(); shown = null
            say("Open a PDF from your phone, Downloads, WhatsApp documents or Drive.")
        }
    }

    /** Draws the current page at the current zoom on the worker thread; a newer request makes an older one give up. */
    private fun render() {
        val r = renderer ?: return
        val viewW = scroller.width
        if (viewW <= 0) { scroller.post { render() }; return }
        val id = ++renderId
        val want = page
        pageText.text = Viewer.pageText(page, count)
        zoomText.text = "${Math.round(zoom * 100)}%"
        store().edit().putInt("page|" + docUri, page).putFloat("zoom", zoom.toFloat()).apply()
        Thread {
            var bmp: Bitmap? = null
            var message: String? = null
            try {
                synchronized(lock) {
                    if (renderer !== r || id != renderId) return@Thread
                    val p = r.javaClass.getMethod("openPage", Int::class.javaPrimitiveType).invoke(r, want)!!
                    try {
                        val w = p.javaClass.getMethod("getWidth").invoke(p) as Int
                        val h = p.javaClass.getMethod("getHeight").invoke(p) as Int
                        val (bw, bh) = Viewer.renderSize(w.toDouble(), h.toDouble(), viewW, zoom)
                        val b = Bitmap.createBitmap(bw, bh, Bitmap.Config.ARGB_8888)
                        b.eraseColor(Color.WHITE)
                        p.javaClass.getMethod("render", Bitmap::class.java, Rect::class.java, Matrix::class.java, Int::class.javaPrimitiveType)
                            .invoke(p, b, null, null, RENDER_FOR_DISPLAY)
                        bmp = b
                    } finally { try { p.javaClass.getMethod("close").invoke(p) } catch (e: Exception) { } }
                }
            } catch (e: InputError) { message = e.message }
            catch (e: OutOfMemoryError) { message = "This page is too large to draw at this zoom. Zoom out." }
            catch (e: Exception) { message = "Page ${want + 1} could not be drawn: it may be damaged." }
            ui.post {
                if (!alive || id != renderId) { bmp?.recycle(); return@post }
                if (message != null) { say(message!!, bad = true); return@post }
                val old = shown
                shown = bmp; pageView.bitmap = bmp
                old?.recycle()
                if (zoom <= 1.0) scroller.scrollTo(0, 0)
            }
        }.start()
    }

    private fun go(to: Int) {
        if (renderer == null || count <= 0) return
        val p = clampPage(to, count)
        if (p == page) { Toast.makeText(this, if (to < 0) "This is the first page." else "This is the last page.", Toast.LENGTH_SHORT).show(); return }
        page = p; render()
    }

    private fun setZoom(z: Double) { if (renderer == null) return; zoom = Viewer.clampZoom(z); render() }

    private fun jump() {
        try { go(Viewer.jump(jumpBox.text.toString(), count)) } catch (e: InputError) { say(e.message ?: "Type a page number.", bad = true) }
    }

    private fun usePlan() {
        if (count <= 0) return
        setField("total", count.toString())
        setField("read", (page + 1).toString())
        Toast.makeText(this, "Plan set: ${Num.fmtSmart(count.toDouble())} pages, page ${page + 1} counted as read.", Toast.LENGTH_LONG).show()
    }

    override fun onResume() {
        super.onResume()
        zoom = Viewer.clampZoom(store().getFloat("zoom", 1f).toDouble())
        // Reopens the document that was open when the app was left (it is closed while the app is away).
        val u = store().getString("doc", null)
        if (u != null && renderer == null && !opening) openDoc(Uri.parse(u), store().getString("docName", null) ?: "PDF")
    }

    override fun onPause() {
        super.onPause()
        // Nothing stays open in the background: the file is let go and the page bitmap freed (the page is remembered).
        docUri?.let { store().edit().putInt("page|$it", page).apply() }
        closeDoc(forget = false)
        pageView.bitmap = null; shown?.recycle(); shown = null
    }

    override fun onDestroy() { alive = false; super.onDestroy() }

    override fun onReset() {
        // Reset clears the reading plan only; recent documents and their pages stay.
    }

    private companion object {
        const val OPEN_PDF = 51
        const val FLAG_PERSISTABLE = 0x40   // Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION (Android 4.4)
        const val RENDER_FOR_DISPLAY = 1    // PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY
        const val LOCKED = "This PDF is password-protected. Android's built-in PDF engine, which this app uses, cannot open protected files. " +
            "Open it in an app that asks for the password, or ask the sender for an unprotected copy."
        const val GONE = "This document can no longer be opened: it was moved or deleted, or the app holding it no longer allows access. Open it again with Open PDF."
    }
}
