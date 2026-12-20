package com.smallapps.breathingcoach

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.media.AudioManager
import android.media.ToneGenerator
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowManager
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity

/** A circle that grows as the lungs fill (fill 0 to 1). */
class BreathView(context: Context) : View(context) {
    var ring = Color.BLUE
    var inside = Color.LTGRAY
    var fill = 0.0
        set(v) { field = v.coerceIn(0.0, 1.0); invalidate() }
    private val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val ringPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val cx = width / 2f
        val cy = height / 2f
        val max = minOf(width, height) / 2f - 6 * resources.displayMetrics.density
        if (max <= 0f) return
        val min = max * 0.3f
        ringPaint.strokeWidth = 2 * resources.displayMetrics.density
        ringPaint.color = inside
        canvas.drawCircle(cx, cy, max, ringPaint) // the outline of full lungs
        fillPaint.color = inside
        val r = (min + (max - min) * fill).toFloat()
        canvas.drawCircle(cx, cy, r, fillPaint)
        ringPaint.color = ring
        canvas.drawCircle(cx, cy, r, ringPaint)
    }
}

class MainActivity : SpecActivity() {
    /** The form's latest values, so the coach follows the pattern chosen below. */
    private var form: Map<String, String> = emptyMap()

    override val spec: AppSpec = buildSpec().let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> form = v; s.compute(v).also { if (!active && ::stepView.isInitialized) show() } }
    }

    private var active = false
    private var running = false
    private var startAt = 0L
    private var pausedMs = 0L
    private var pattern = Pattern(4000, 4000, 4000, 4000)
    private var total = 0
    private var lastStep: Step? = null
    private var beeps = false
    private var tone: ToneGenerator? = null
    private val handler = Handler(Looper.getMainLooper())
    private val ticker = object : Runnable {
        override fun run() {
            if (!running) return
            tick()
            if (running) handler.postDelayed(this, 33)
        }
    }
    private lateinit var circle: BreathView
    private lateinit var stepView: TextView
    private lateinit var infoView: TextView
    private lateinit var startBtn: Button

    private fun chosen(): Pair<Pattern, Int> {
        val v = form.ifEmpty { spec.defaults() }
        return try {
            val p = pattern(v)
            p to breathsIn(p, Num.parseInt(v["minutes"], "Session length", min = 1, max = 60))
        } catch (e: InputError) {
            Pattern(4000, 4000, 4000, 4000) to 11
        }
    }

    override fun liveView(): View {
        val st = store()
        beeps = st.getBoolean("beeps", false)
        active = st.getBoolean("active", false)
        pausedMs = st.getLong("pausedMs", 0L)
        total = st.getInt("total", 11)
        pattern = Pattern(st.getInt("in", 4000), st.getInt("h1", 4000), st.getInt("out", 4000), st.getInt("h2", 4000))
        if (pattern.inMs < 1 || pattern.outMs < 1 || total < 1) active = false
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        stepView = text("", 24f, brand, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(stepView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        circle = BreathView(this).apply { ring = brand; inside = brandSoft }
        box.addView(circle, LinearLayout.LayoutParams(MATCH_PARENT, dp(220)))
        infoView = text("", 13f, muted).apply { gravity = Gravity.CENTER }
        box.addView(infoView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        startBtn = Button(this).apply { minWidth = 0; minimumWidth = 0; minHeight = dp(56); setOnClickListener { if (running) pause() else start() } }
        row.addView(startBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 2f))
        row.addView(Button(this).apply { text = "Stop"; minWidth = 0; minimumWidth = 0; minHeight = dp(56); setOnClickListener { stop() } },
            LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        box.addView(CheckBox(this).apply {
            text = "Soft beep when the step changes"
            isChecked = beeps
            setOnCheckedChangeListener { _, c -> beeps = c; store().edit().putBoolean("beeps", c).apply() }
        })
        show()
        return box
    }

    private fun elapsed(): Long = if (running) SystemClock.elapsedRealtime() - startAt else pausedMs

    private fun start() {
        if (!active) {
            val (p, n) = chosen()
            pattern = p; total = n; pausedMs = 0L; lastStep = null; active = true
        }
        startAt = SystemClock.elapsedRealtime() - pausedMs
        running = true
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        handler.removeCallbacks(ticker)
        handler.post(ticker)
        show()
    }

    private fun pause() {
        if (running) pausedMs = SystemClock.elapsedRealtime() - startAt
        running = false
        handler.removeCallbacks(ticker)
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        show()
    }

    private fun stop() {
        pause()
        active = false
        pausedMs = 0L
        show()
    }

    private fun tick() {
        val t = elapsed()
        if (t >= pattern.cycleMs.toLong() * total) {
            tone?.startTone(ToneGenerator.TONE_PROP_ACK, 300)
            stop()
            stepView.text = "Well done"
            infoView.text = "$total ${if (total == 1) "breath" else "breaths"} finished. Breathe normally for a moment."
            return
        }
        val m = momentAt(pattern, t)
        if (beeps && lastStep != null && m.step != lastStep) tone?.startTone(ToneGenerator.TONE_PROP_BEEP, 120)
        lastStep = m.step
        show()
    }

    private fun show() {
        if (!active) {
            val (p, n) = chosen()
            stepView.text = "Ready"
            circle.fill = 0.0
            infoView.text = "${secs(p.cycleMs)} s a breath · $n breaths · ${ms(p.cycleMs.toLong() * n / 1000)}"
            startBtn.text = "Start"
            return
        }
        val t = elapsed()
        val m = momentAt(pattern, t)
        stepView.text = "${m.step.say} · ${m.secondsLeft}" + if (!running) " (paused)" else ""
        circle.fill = m.fill
        val leftSec = (pattern.cycleMs.toLong() * total - t + 999) / 1000
        infoView.text = "Breath ${minOf(m.breath, total)} of $total · ${ms(leftSec)} left"
        startBtn.text = if (running) "Pause" else "Resume"
    }

    override fun onResume() {
        super.onResume()
        tone = try { ToneGenerator(AudioManager.STREAM_MUSIC, 50) } catch (e: RuntimeException) { null }
    }

    override fun onPause() {
        super.onPause()
        // Nothing runs in the background: leaving the app (or turning the phone) pauses the session.
        pause()
        tone?.release(); tone = null
        store().edit().putBoolean("active", active).putLong("pausedMs", pausedMs).putInt("total", total)
            .putInt("in", pattern.inMs).putInt("h1", pattern.holdInMs).putInt("out", pattern.outMs).putInt("h2", pattern.holdOutMs).apply()
    }

    override fun onReset() {
        handler.removeCallbacksAndMessages(null)
        active = false; running = false
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        store().edit().clear().apply()
    }
}
