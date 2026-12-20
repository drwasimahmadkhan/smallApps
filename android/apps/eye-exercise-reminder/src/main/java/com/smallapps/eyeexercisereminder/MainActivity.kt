package com.smallapps.eyeexercisereminder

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
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity
import java.time.LocalDate

class MainActivity : SpecActivity() {
    /** The form's latest values, so the timer uses the minutes and seconds typed below. */
    private var form: Map<String, String> = emptyMap()

    override val spec: AppSpec = buildSpec { store().getString("log", "") ?: "" }.let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> form = v; s.compute(v).also { if (!active && ::timeView.isInitialized) show() } }
    }

    private var active = false
    private var running = false
    private var startAt = 0L
    private var pausedMs = 0L
    private var workSec = 1200
    private var lookSec = 20
    private var feet = 20.0
    private var counted = 0 // breaks of this run already saved
    private var wasLooking = false
    private var tone: ToneGenerator? = null
    private val handler = Handler(Looper.getMainLooper())
    private val ticker = object : Runnable {
        override fun run() {
            if (!running) return
            tick()
            handler.postDelayed(this, 250)
        }
    }
    private lateinit var modeView: TextView
    private lateinit var timeView: TextView
    private lateinit var infoView: TextView
    private lateinit var startBtn: Button

    /** Work seconds, look-away seconds and feet from the form (defaults if the form has a mistake). */
    private fun settings(): Triple<Int, Int, Double> {
        val v = form.ifEmpty { spec.defaults() }
        return try {
            Triple(Num.parseInt(v["every"], "Break every", min = 5, max = 120) * 60,
                Num.parseInt(v["look"], "Look away for", min = 5, max = 300),
                Num.parse(v["feet"], "Distance in feet", min = 3.0, max = 1000.0))
        } catch (e: InputError) {
            Triple(1200, 20, 20.0)
        }
    }

    override fun liveView(): View {
        val s = store()
        active = s.getBoolean("active", false)
        running = s.getBoolean("running", false)
        startAt = s.getLong("startAt", 0L)
        pausedMs = s.getLong("pausedMs", 0L)
        workSec = s.getInt("workSec", 1200).coerceAtLeast(60)
        lookSec = s.getInt("lookSec", 20).coerceAtLeast(1)
        feet = s.getFloat("feet", 20f).toDouble()
        counted = s.getInt("counted", 0)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        modeView = text("", 18f, ink, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(modeView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        timeView = text("", 56f, brand, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(timeView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        infoView = text("", 13f, muted).apply { gravity = Gravity.CENTER }
        box.addView(infoView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        // Small minimum widths so the three buttons fit a narrow phone; a long label wraps instead of being cut.
        fun Button.fit() = apply { minWidth = 0; minimumWidth = 0; minHeight = dp(56) }
        startBtn = Button(this).fit().apply { setOnClickListener { if (running) pause() else start() } }
        row.addView(startBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1.4f))
        row.addView(Button(this).fit().apply { text = "Break now"; setOnClickListener { jumpToBreak() } }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1.4f))
        row.addView(Button(this).fit().apply { text = "Stop"; setOnClickListener { stop() } }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        wasLooking = active && cycleAt(workSec, lookSec, elapsedSec()).lookingAway
        show()
        return box
    }

    private fun elapsedSec(): Long = (if (running) SystemClock.elapsedRealtime() - startAt else pausedMs) / 1000

    private fun start() {
        if (!active) {
            val (w, l, f) = settings()
            workSec = w; lookSec = l; feet = f
            pausedMs = 0L; counted = 0; wasLooking = false; active = true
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

    private fun jumpToBreak() {
        if (!active) start()
        val now = elapsedSec()
        val to = breakNow(workSec, lookSec, now)
        // Move the start back so the clock reads [to] seconds, keeping the part of a second already gone.
        if (running) startAt -= (to - now) * 1000 else pausedMs += (to - now) * 1000
        tick()
    }

    private fun tick() {
        val c = cycleAt(workSec, lookSec, elapsedSec())
        if (c.lookingAway && !wasLooking) beep(2)
        if (c.breaksDone > counted) {
            // A look-away part has ended: save one line per finished break.
            val old = (store().getString("log", "") ?: "").lines().filter { it.isNotBlank() }
            val add = List(c.breaksDone - counted) { LocalDate.now().toString() }
            store().edit().putString("log", (old + add).takeLast(2000).joinToString("\n")).apply()
            counted = c.breaksDone
            beep(1)
            refreshResult()
        }
        wasLooking = c.lookingAway
        show()
    }

    private fun beep(times: Int) {
        for (i in 0 until times) handler.postDelayed({ tone?.startTone(ToneGenerator.TONE_PROP_BEEP, 250) }, i * 400L)
    }

    private fun show() {
        if (!active) {
            val (w, l, f) = settings()
            modeView.text = "Ready"
            timeView.text = minClock(w.toLong())
            infoView.text = "Every ${w / 60} min: look ${Num.fmt(metres(f), 1)} m away for $l s. Keep this app open while you work."
            startBtn.text = "Start"
            return
        }
        val c = cycleAt(workSec, lookSec, elapsedSec())
        val paused = if (running) "" else " (paused)"
        if (c.lookingAway) {
            modeView.text = "Look at something ${Num.fmt(metres(feet), 1)} m (${Num.fmtSmart(feet)} ft) away$paused"
            timeView.text = "${c.secondsLeft} s"
        } else {
            modeView.text = "Work · next eye break in$paused"
            timeView.text = minClock(c.secondsLeft.toLong())
        }
        infoView.text = "Breaks done in this run: ${c.breaksDone}"
        startBtn.text = if (running) "Pause" else "Resume"
    }

    private fun minClock(sec: Long) = "${sec / 60}:${(sec % 60).toString().padStart(2, '0')}"

    override fun onResume() {
        super.onResume()
        tone = try { ToneGenerator(AudioManager.STREAM_MUSIC, 80) } catch (e: RuntimeException) { null }
        if (running) {
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            handler.removeCallbacks(ticker)
            handler.post(ticker)
        }
    }

    override fun onPause() {
        super.onPause()
        // Turning the phone keeps the timer going; leaving the app pauses it, as nothing runs in the background.
        if (!isChangingConfigurations) pause()
        handler.removeCallbacksAndMessages(null)
        tone?.release(); tone = null
        store().edit().putBoolean("active", active).putBoolean("running", running).putLong("startAt", startAt)
            .putLong("pausedMs", pausedMs).putInt("workSec", workSec).putInt("lookSec", lookSec)
            .putFloat("feet", feet.toFloat()).putInt("counted", counted).apply()
    }

    override fun onReset() {
        handler.removeCallbacksAndMessages(null)
        active = false; running = false
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        store().edit().clear().apply()
    }
}
