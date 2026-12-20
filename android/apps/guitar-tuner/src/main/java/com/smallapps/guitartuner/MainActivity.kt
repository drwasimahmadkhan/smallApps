package com.smallapps.guitartuner

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.MicReader
import com.smallapps.common.Num
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity
import java.util.Locale
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

/** A half-circle meter from −50 to +50 cents, with a green zone for ±5 cents and a needle (no text drawn). */
class NeedleView(context: Context) : View(context) {
    var cents: Double? = null
        set(v) { field = v; invalidate() }
    var line = Color.GRAY
    var needle = Color.BLACK
    var good = Color.parseColor("#2E7D32")
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND }
    private val box = RectF()

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val d = resources.displayMetrics.density
        val pad = 10 * d
        val cx = width / 2f
        val cy = height - pad
        val r = minOf(width / 2f - pad, height - 2 * pad)
        if (r <= 0f) return
        box.set(cx - r, cy - r, cx + r, cy + r)
        paint.strokeWidth = 3 * d; paint.color = line
        canvas.drawArc(box, 180f, 180f, false, paint)
        paint.strokeWidth = 8 * d; paint.color = good
        canvas.drawArc(box, 270f - 8f, 16f, false, paint) // ±5 cents at 1.6° a cent
        paint.strokeWidth = 2 * d; paint.color = line
        for (c in -50..50 step 10) {
            val a = Math.toRadians(270.0 + c * 1.6)
            val inner = if (c % 50 == 0) r * 0.78f else r * 0.88f
            canvas.drawLine(cx + (cos(a) * inner).toFloat(), cy + (sin(a) * inner).toFloat(),
                cx + (cos(a) * r).toFloat(), cy + (sin(a) * r).toFloat(), paint)
        }
        val c = cents ?: return
        val a = Math.toRadians(270.0 + c.coerceIn(-50.0, 50.0) * 1.6)
        paint.strokeWidth = 4 * d; paint.color = if (abs(c) <= 5) good else needle
        canvas.drawLine(cx, cy, cx + (cos(a) * r * 0.92).toFloat(), cy + (sin(a) * r * 0.92).toFloat(), paint)
    }
}

class MainActivity : SpecActivity() {
    private val base = buildSpec()

    /** The tuning, A4 and capo typed below; the live tuner keeps the last good ones while a field has a mistake. */
    @Volatile private var current = Setup(Tuning.STANDARD, 440.0, 0)

    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        try { current = setup(v) } catch (e: InputError) { }
        base.compute(v)
    }

    private val ui = Handler(Looper.getMainLooper())
    private val mic = MicReader(4096, { block ->
        val p = listen(block, MicReader.RATE)
        ui.post { show(p) }
    }, { msg -> ui.post { hint.text = msg } })

    private var pitch: Double? = null
    private var misses = 0
    private var asked = false

    private lateinit var note: TextView
    private lateinit var detail: TextView
    private lateinit var hint: TextView
    private lateinit var meter: NeedleView
    private lateinit var refused: LinearLayout

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        note = text("—", 48f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(note, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        meter = NeedleView(this).apply { line = muted; needle = ink }
        box.addView(meter, LinearLayout.LayoutParams(MATCH_PARENT, dp(130)))
        detail = text("", 16f, ink, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(detail, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        hint = text("Starting the microphone…", 14f, muted).apply { gravity = Gravity.CENTER_HORIZONTAL; setPadding(0, dp(4), 0, 0) }
        box.addView(hint, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        refused = permissionNotice("The tuner needs ${Permissions.describe(Permissions.RECORD_AUDIO)} to hear your strings. " +
            "Sound is analysed on the phone only; nothing is recorded or sent. The note calculator below works without it.") {
            requestPermission(Permissions.RECORD_AUDIO) { begin() }
        }
        box.addView(refused)
        box.addView(compactButton("Use this reading below") {
            pitch?.let { setField("freq", String.format(Locale.US, "%.2f", it)) }
        }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { gravity = Gravity.CENTER_HORIZONTAL; topMargin = dp(4) })
        return box
    }

    private fun begin() {
        if (!onScreen) return
        if (hasPermission(Permissions.RECORD_AUDIO)) {
            refused.visibility = View.GONE
            if (!mic.isRunning) { hint.text = "Pluck one open string."; mic.start() }
        } else {
            refused.visibility = View.VISIBLE
            hint.text = "Waiting for microphone permission."
            if (!asked) { asked = true; requestPermission(Permissions.RECORD_AUDIO) { begin() } }
        }
    }

    private fun show(p: Double?) {
        if (!onScreen) return
        if (p == null) {
            if (++misses >= 6) { pitch = null; meter.cents = null; note.setTextColor(muted); hint.text = "Pluck one open string." }
            return
        }
        misses = 0
        val f = smoothPitch(pitch, p, 0.35)
        pitch = f
        val s = current
        val pick = nearestString(f, s.strings(), s.a4)
        val (midi, off) = nearestNote(f, s.a4)
        note.setTextColor(brand)
        if (abs(pick.cents) <= 50) {
            note.text = noteName(pick.midi)
            meter.cents = pick.cents
            detail.text = "${Num.fmt(f, 1)} Hz · ${signedCents(pick.cents)}"
            hint.text = "String ${pick.number}: ${advice(pick.cents)}"
        } else {
            note.text = noteName(midi)
            meter.cents = off
            detail.text = "${Num.fmt(f, 1)} Hz · ${signedCents(off)}"
            hint.text = "Not an open string of ${s.tuning.label.substringBefore(" (")}" + if (s.capo > 0) " with capo ${s.capo}." else "."
        }
    }

    override fun onResume() {
        super.onResume()
        begin()
    }

    override fun onPause() {
        super.onPause()
        mic.stop()
    }

    override fun onReset() {
        mic.stop()
    }
}
