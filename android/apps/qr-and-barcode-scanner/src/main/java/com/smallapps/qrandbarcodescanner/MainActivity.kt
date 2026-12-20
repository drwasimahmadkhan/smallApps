package com.smallapps.qrandbarcodescanner

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.OldCamera
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity
import java.time.LocalDateTime

class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private val ui = Handler(Looper.getMainLooper())
    private var worker: HandlerThread? = null
    private var workHandler: Handler? = null
    @Volatile private var busy = false
    private var asked = false
    private var paused = false
    // A product barcode counts only after the same digits were read twice within two seconds.
    private var lastBar: String? = null
    private var lastBarAt = 0L
    private var shown: Pair<String, String>? = null // type, content

    private lateinit var cam: OldCamera
    private lateinit var status: TextView
    private lateinit var refused: LinearLayout
    private lateinit var resultBox: LinearLayout
    private lateinit var resultTitle: TextView
    private lateinit var resultText: TextView
    private lateinit var warnText: TextView
    private lateinit var torchBtn: Button

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        cam = OldCamera(this) { msg -> status.text = msg }
        cam.maxHeight = dp(360)
        cam.onFrame = { data, w, h -> onFrame(data, w, h) }
        box.addView(cam.view, LinearLayout.LayoutParams(MATCH_PARENT, dp(260)).apply { gravity = Gravity.CENTER_HORIZONTAL })
        status = text("Point the camera at a QR code or a product barcode. Tap the picture to focus.", 14f, muted).apply { setPadding(0, dp(6), 0, 0) }
        box.addView(status)
        refused = permissionNotice("The scanner needs ${Permissions.describe(Permissions.CAMERA)}. Pictures stay on the phone: " +
            "nothing is saved or sent. The barcode checker below works without it.") { requestPermission(Permissions.CAMERA) { begin() } }
        box.addView(refused)
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        torchBtn = compactButton("Light on") { toggleTorch() }
        row.addView(torchBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(compactButton("Scan again") { scanAgain() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        resultBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE; setPadding(dp(12), dp(10), dp(12), dp(10)); background = rounded(brandSoft) }
        resultTitle = text("", 13f, muted, bold = true)
        resultText = text("", 17f, ink, bold = true).apply { setTextIsSelectable(true) }
        warnText = text("", 14f, err).apply { setPadding(0, dp(6), 0, 0) }
        resultBox.addView(resultTitle); resultBox.addView(resultText); resultBox.addView(warnText)
        val acts = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        acts.addView(compactButton("Copy") { copy() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        acts.addView(compactButton("Save to history") { save() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        resultBox.addView(acts, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(resultBox, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        return box
    }

    /** Opens the camera if allowed; asks once on the first visit, then shows the notice with "Ask again". */
    private fun begin() {
        if (!onScreen) return
        if (!hasPermission(Permissions.CAMERA)) {
            refused.visibility = View.VISIBLE
            status.text = "Waiting for camera permission."
            if (!asked) { asked = true; requestPermission(Permissions.CAMERA) { begin() } }
            return
        }
        refused.visibility = View.GONE
        if (worker == null) {
            val t = HandlerThread("decoder").also { it.start() }
            worker = t; workHandler = Handler(t.looper)
        }
        if (cam.open()) {
            torchBtn.isEnabled = cam.hasTorch
            torchBtn.text = "Light on"
            if (!paused) status.text = "Point the camera at a QR code or a product barcode. Tap the picture to focus."
        }
    }

    private fun onFrame(data: ByteArray, w: Int, h: Int) {
        val wh = workHandler
        if (busy || paused || wh == null) { cam.giveBack(data); return }
        busy = true
        wh.post {
            val qr = try { QrDetect.scan(data, w, h) } catch (e: Exception) { null }
            val bar = if (qr == null) try { Barcode.scan(data, w, h) } catch (e: Exception) { null } else null
            ui.post {
                busy = false
                cam.giveBack(data)
                if (!onScreen || paused) return@post
                when {
                    qr != null -> show("QR", qr.text, "QR code, version ${qr.version}, level ${qr.level}")
                    bar != null -> {
                        val now = SystemClock.elapsedRealtime()
                        if (bar.digits == lastBar && now - lastBarAt < 2000) show(bar.type, bar.digits, bar.type)
                        lastBar = bar.digits; lastBarAt = now
                    }
                }
            }
        }
    }

    private fun show(type: String, content: String, title: String) {
        paused = true
        shown = type to content
        val kind = if (type == "QR") kindOf(content) else "Product barcode"
        resultTitle.text = "$title · $kind"
        resultText.text = content.ifEmpty { "(empty code)" }
        val notes = ArrayList<String>()
        if (kind == "Link") notes += linkWarnings(content)
        wifiInfo(content)?.let { (ssid, sec, pass) ->
            notes += "Wi-Fi network: $ssid ($sec)" + if (pass.isNotEmpty()) ". Password: $pass" else ""
        }
        if (type != "QR") {
            val check = checkCode(content)
            check.firstOrNull { it.first == "Number issued by" }?.let { notes += "Number issued by: ${it.second}" }
        }
        warnText.text = notes.joinToString("\n")
        warnText.visibility = if (notes.isEmpty()) View.GONE else View.VISIBLE
        resultBox.visibility = View.VISIBLE
        status.text = "Found a code. Press \"Scan again\" for the next one."
    }

    private fun scanAgain() {
        paused = false
        lastBar = null
        shown = null
        resultBox.visibility = View.GONE
        status.text = "Point the camera at a QR code or a product barcode. Tap the picture to focus."
    }

    private fun copy() {
        val (_, content) = shown ?: return
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("Scanned code", content))
        Toast.makeText(this, "Copied", Toast.LENGTH_SHORT).show()
    }

    private fun save() {
        val (type, content) = shown ?: return
        if (content.isBlank()) return
        val line = historyLine(LocalDateTime.now(), type, content)
        val log = currentValues()["history"].orEmpty().trimEnd()
        setField("history", if (log.isEmpty()) line else "$log\n$line")
        Toast.makeText(this, "Saved to the history below", Toast.LENGTH_SHORT).show()
    }

    private fun toggleTorch() {
        if (!cam.isOpen) return
        if (!cam.torch(!cam.torchOn)) { Toast.makeText(this, "The light could not be switched on.", Toast.LENGTH_SHORT).show(); return }
        torchBtn.text = if (cam.torchOn) "Light off" else "Light on"
    }

    override fun onResume() {
        super.onResume()
        begin()
    }

    override fun onPause() {
        super.onPause()
        // Nothing runs in the background: the camera and the decoding thread stop when the app leaves the screen.
        cam.release()
        torchBtn.text = "Light on"
        worker?.quit()
        worker = null; workHandler = null
        busy = false
    }

    override fun onReset() {
        cam.release()
        worker?.quit()
        worker = null; workHandler = null
    }
}
