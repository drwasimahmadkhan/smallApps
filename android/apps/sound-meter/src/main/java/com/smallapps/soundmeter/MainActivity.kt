package com.smallapps.soundmeter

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
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.MicReader
import com.smallapps.common.Num
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** A horizontal bar from 30 to 130 dB: green below 70, amber to 85, red from 85 (the NIOSH 8-hour level). */
class LevelBar(context: Context) : View(context) {
    var level = Double.NaN
        set(v) { field = v; invalidate() }
    var track = Color.LTGRAY
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val box = RectF()

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val r = height / 2f
        paint.color = track
        box.set(0f, 0f, width.toFloat(), height.toFloat())
        canvas.drawRoundRect(box, r, r, paint)
        if (level.isNaN()) return
        val f = ((level - 30) / 100).coerceIn(0.0, 1.0).toFloat()
        paint.color = when { level < 70 -> Color.parseColor("#2E7D32"); level < 85 -> Color.parseColor("#B26A00"); else -> Color.parseColor("#B42318") }
        box.set(0f, 0f, maxOf(height.toFloat(), width * f), height.toFloat())
        canvas.drawRoundRect(box, r, r, paint)
    }
}

class MainActivity : SpecActivity() {
    private val base = buildSpec()

    /** The typed calibration offset; the live meter keeps working even while the log below has a mistake. */
    @Volatile private var offset = DEFAULT_OFFSET

    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        try { offset = Num.parse(v["offset"], "the calibration offset", 80.0, 150.0) } catch (e: InputError) { }
        base.compute(v)
    }

    private val ui = Handler(Looper.getMainLooper())
    private val mic = MicReader(BLOCK, { block ->
        val level = dbfs(rms(block))
        val clip = clippedShare(block)
        ui.post { show(level, clip) }
    }, { msg -> ui.post { status.text = msg } })

    // Kept in dBFS, so a new offset applies to the whole session.
    private var stats = LevelStats(BLOCK / MicReader.RATE.toDouble())
    private var shown: Double? = null
    private var asked = false
    private var holdScreen = false

    private lateinit var big: TextView
    private lateinit var status: TextView
    private lateinit var bar: LevelBar
    private lateinit var refused: LinearLayout

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("— dB", 44f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        bar = LevelBar(this).apply { track = brandSoft }
        box.addView(bar, LinearLayout.LayoutParams(MATCH_PARENT, dp(16)).apply { topMargin = dp(4); bottomMargin = dp(6) })
        status = text("Starting the microphone…", 14f, muted)
        box.addView(status)
        refused = permissionNotice("The sound meter needs ${Permissions.describe(Permissions.RECORD_AUDIO)}. " +
            "Sound is measured on the phone only; nothing is recorded or sent. The calculator below works without it.") {
            requestPermission(Permissions.RECORD_AUDIO) { begin() }
        }
        box.addView(refused)
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        row.addView(compactButton("Restart") { restart() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(compactButton("Add to log") { addToLog() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        holdScreen = store().getBoolean("hold", false)
        box.addView(CheckBox(this).apply {
            text = "Keep the screen on while measuring"
            isChecked = holdScreen
            setOnCheckedChangeListener { _, c -> holdScreen = c; store().edit().putBoolean("hold", c).apply(); keepScreenOn(c && mic.isRunning) }
        })
        return box
    }

    /** Starts the microphone if allowed; asks once on the first visit, then shows the notice with "Ask again". */
    private fun begin() {
        if (!onScreen) return
        if (hasPermission(Permissions.RECORD_AUDIO)) {
            refused.visibility = View.GONE
            if (!mic.isRunning) { status.text = "Listening…"; mic.start() }
            keepScreenOn(holdScreen)
        } else {
            refused.visibility = View.VISIBLE
            status.text = "Waiting for microphone permission."
            if (!asked) { asked = true; requestPermission(Permissions.RECORD_AUDIO) { begin() } }
        }
    }

    private fun show(levelDbfs: Double, clip: Double) {
        if (!onScreen) return
        stats.add(levelDbfs)
        val s = smoothDb(shown, levelDbfs, 0.3)
        shown = s
        val db = s + offset
        big.text = "${Num.fmt(db, 0)} dB"
        bar.level = db
        val lines = ArrayList<String>()
        lines += "${Num.fmt(s, 1)} dBFS · offset ${Num.fmtSmart(offset)} dB"
        lines += "Min ${Num.fmt(stats.min + offset, 0)} · average (Leq) ${Num.fmt(stats.leq + offset, 0)} · max ${Num.fmt(stats.max + offset, 0)} dB " +
            "over ${duration(stats.seconds / 60)}"
        if (clip > 0.001) lines += "Too loud for the microphone: the real level is higher than shown."
        else if (s <= -90) lines += "Very quiet, near what the microphone can pick up."
        status.text = lines.joinToString("\n")
    }

    private fun restart() {
        stats = LevelStats(BLOCK / MicReader.RATE.toDouble())
        shown = null
        big.text = "— dB"
        bar.level = Double.NaN
    }

    /** Writes the session's average and length as a new line of the noise log below. */
    private fun addToLog() {
        if (stats.seconds < 1.0) { Toast.makeText(this, "Measure for at least a second first.", Toast.LENGTH_SHORT).show(); return }
        val minutes = maxOf(0.1, Num.round(stats.seconds / 60, 1))
        val line = "Meter at ${SimpleDateFormat("HH:mm", Locale.US).format(Date())}, ${Num.fmt(stats.leq + offset, 0)}, ${Num.fmtSmart(minutes)}"
        val log = currentValues()["log"].orEmpty().trimEnd()
        setField("log", if (log.isEmpty()) line else "$log\n$line")
        Toast.makeText(this, "Added: $line", Toast.LENGTH_SHORT).show()
        restart()
    }

    override fun onResume() {
        super.onResume()
        begin()
    }

    override fun onPause() {
        super.onPause()
        mic.stop()
        keepScreenOn(false)
    }

    override fun onReset() {
        mic.stop()
        store().edit().clear().apply()
    }

    private companion object { const val BLOCK = 4410 } // 0.1 s at 44,100 Hz
}
