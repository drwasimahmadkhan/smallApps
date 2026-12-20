package com.smallapps.pomodorofocus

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
import com.smallapps.common.SpecActivity
import java.time.LocalDate

class MainActivity : SpecActivity() {
    /** The form's latest values, so the timer uses the minutes typed below. */
    private var form: Map<String, String> = emptyMap()

    override val spec: AppSpec = buildSpec { store().getString("log", "") ?: "" }.let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> form = v; s.compute(v).also { if (fresh && ::timeView.isInitialized) show() } }
    }

    private var phase = Phase.FOCUS
    private var focusDone = 0
    private var running = false
    private var fresh = true // the phase has not been started yet, so it follows the form's minutes
    private var endAt = 0L
    private var leftMs = 0L
    private var phaseMinutes = 25
    private var tone: ToneGenerator? = null
    private val handler = Handler(Looper.getMainLooper())
    private val ticker = object : Runnable {
        override fun run() {
            if (!running) return
            if (endAt - SystemClock.elapsedRealtime() <= 0) complete() else show()
            handler.postDelayed(this, 250)
        }
    }
    private lateinit var phaseView: TextView
    private lateinit var timeView: TextView
    private lateinit var todayView: TextView
    private lateinit var startBtn: Button

    private fun settings(): Timing = try {
        timing(form.ifEmpty { spec.defaults() })
    } catch (e: InputError) {
        Timing(25, 5, 15, 4)
    }

    override fun liveView(): View {
        val s = store()
        phase = Phase.values().firstOrNull { it.name == s.getString("phase", "") } ?: Phase.FOCUS
        focusDone = s.getInt("focusDone", 0)
        running = s.getBoolean("running", false)
        fresh = s.getBoolean("fresh", true)
        endAt = s.getLong("endAt", 0L)
        leftMs = s.getLong("leftMs", 0L)
        phaseMinutes = s.getInt("phaseMinutes", 25)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        phaseView = text("", 16f, ink, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(phaseView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        timeView = text("", 56f, brand, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(timeView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun button(label: String, weight: Float, click: () -> Unit) = Button(this).apply {
            text = label
            minWidth = 0; minimumWidth = 0; minHeight = dp(56) // fits a narrow phone
            setOnClickListener { click() }
            row.addView(this, LinearLayout.LayoutParams(0, WRAP_CONTENT, weight))
        }
        startBtn = button("Start", 2f) { if (running) pause() else start() }
        button("Skip", 1f) { skip() }
        button("Stop", 1f) { stop() }
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        todayView = text("", 13f, muted).apply { gravity = Gravity.CENTER; setPadding(0, dp(6), 0, 0) }
        box.addView(todayView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        show()
        return box
    }

    private fun start() {
        if (fresh) {
            phaseMinutes = minutesOf(phase, settings())
            leftMs = phaseMinutes * 60_000L
            fresh = false
        }
        endAt = SystemClock.elapsedRealtime() + leftMs
        running = true
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        handler.removeCallbacks(ticker)
        handler.post(ticker)
        show()
    }

    private fun pause() {
        if (running) leftMs = maxOf(0L, endAt - SystemClock.elapsedRealtime())
        running = false
        handler.removeCallbacks(ticker)
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        show()
    }

    /** The phase ran to the end: a finished focus session is saved and its break starts by itself. */
    private fun complete() {
        if (phase == Phase.FOCUS) {
            val line = logLine(LocalDate.now(), phaseMinutes, form["task"].orEmpty())
            val old = (store().getString("log", "") ?: "").lines().filter { it.isNotBlank() }
            store().edit().putString("log", (old + line).takeLast(3000).joinToString("\n")).apply()
            focusDone++
            beep(2)
            phase = nextPhase(Phase.FOCUS, focusDone, settings().every)
            phaseMinutes = minutesOf(phase, settings())
            leftMs = phaseMinutes * 60_000L
            endAt = SystemClock.elapsedRealtime() + leftMs
            fresh = false
            refreshResult()
        } else {
            beep(3)
            phase = Phase.FOCUS
            fresh = true
            pause()
        }
        show()
    }

    private fun skip() {
        pause()
        phase = nextPhase(phase, focusDone, settings().every)
        fresh = true
        show()
    }

    private fun stop() {
        pause()
        phase = Phase.FOCUS
        focusDone = 0
        fresh = true
        show()
    }

    private fun beep(times: Int) {
        for (i in 0 until times) handler.postDelayed({ tone?.startTone(ToneGenerator.TONE_PROP_BEEP, 200) }, i * 350L)
    }

    private fun show() {
        val t = settings()
        val ms = when {
            running -> endAt - SystemClock.elapsedRealtime()
            fresh -> minutesOf(phase, t) * 60_000L
            else -> leftMs
        }
        timeView.text = clock((ms + 999) / 1000)
        val inRound = focusDone % t.every
        phaseView.text = when (phase) {
            Phase.FOCUS -> "Focus · session ${inRound + 1} of ${t.every} in this round"
            else -> "${phase.label} · $focusDone focus ${if (focusDone == 1) "session" else "sessions"} done"
        } + if (!running && !fresh) " (paused)" else ""
        startBtn.text = when { running -> "Pause"; fresh -> "Start"; else -> "Resume" }
        val today = LocalDate.now().toString()
        val n = (store().getString("log", "") ?: "").lines().count { it.startsWith(today) }
        todayView.text = if (n == 0) "Finished focus sessions are saved to your stats below."
        else "The timer saved $n focus ${if (n == 1) "session" else "sessions"} today."
    }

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
        if (!isChangingConfigurations) pause() else handler.removeCallbacks(ticker)
        handler.removeCallbacksAndMessages(null)
        tone?.release(); tone = null
        store().edit().putString("phase", phase.name).putInt("focusDone", focusDone).putBoolean("running", running)
            .putBoolean("fresh", fresh).putLong("endAt", endAt).putLong("leftMs", leftMs).putInt("phaseMinutes", phaseMinutes).apply()
    }

    override fun onReset() {
        handler.removeCallbacksAndMessages(null)
        running = false
        fresh = true
        phase = Phase.FOCUS
        focusDone = 0
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        store().edit().clear().apply()
    }
}
