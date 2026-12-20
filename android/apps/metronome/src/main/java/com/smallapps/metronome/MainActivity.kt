package com.smallapps.metronome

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
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.SpecActivity

/** One dot for each beat of the bar; the current beat is filled, the first beat is drawn larger. */
class BeatDots(context: Context) : View(context) {
    var on = Color.BLUE
    var off = Color.LTGRAY
    var beats = 4
        set(v) { field = v; invalidate() }
    var current = -1
        set(v) { field = v; invalidate() }
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (beats < 1 || width == 0) return
        val slot = width.toFloat() / beats
        val big = minOf(slot * 0.4f, height * 0.45f)
        for (i in 0 until beats) {
            paint.color = if (i == current) on else off
            canvas.drawCircle(slot * (i + 0.5f), height / 2f, if (i == 0) big else big * 0.7f, paint)
        }
    }
}

class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private var bpm = 100
    private var beats = 4
    private var running = false
    private var anchor = 0L
    private var n = 0L // clicks since [anchor], for timing
    private var beat = 0L // beats since Start, for the accent on the first beat of each bar
    private val taps = ArrayList<Long>()
    private var tone: ToneGenerator? = null
    private val handler = Handler(Looper.getMainLooper())
    private val click = object : Runnable {
        override fun run() {
            if (!running) return
            val s = strength(beat, beats, 1)
            tone?.startTone(if (s == 2) ToneGenerator.TONE_DTMF_D else ToneGenerator.TONE_DTMF_1, 35)
            dots.current = (beat % beats).toInt()
            beat++
            n++
            handler.postAtTime(this, clickAt(anchor, n, beatMs(bpm.toDouble())))
        }
    }
    private lateinit var bpmView: TextView
    private lateinit var nameView: TextView
    private lateinit var beatsBtn: Button
    private lateinit var startBtn: Button
    private lateinit var dots: BeatDots

    override fun liveView(): View {
        bpm = clampBpm(store().getInt("bpm", 100))
        beats = store().getInt("beats", 4).coerceIn(1, 12)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        bpmView = text("", 56f, brand, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(bpmView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        nameView = text("", 13f, muted).apply { gravity = Gravity.CENTER }
        box.addView(nameView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        dots = BeatDots(this).apply { on = brand; off = brandSoft }
        box.addView(dots, LinearLayout.LayoutParams(MATCH_PARENT, dp(36)).apply { topMargin = dp(8) })
        val steps = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        listOf(-5, -1, 1, 5).forEach { d ->
            steps.addView(Button(this).apply {
                minWidth = 0; minimumWidth = 0 // four buttons must fit a narrow phone
                text = if (d > 0) "+$d" else "−${-d}"
                setOnClickListener { setBpm(bpm + d) }
            }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        }
        box.addView(steps, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        beatsBtn = Button(this).apply {
            setOnClickListener {
                beats = if (beats >= 12) 1 else beats + 1
                store().edit().putInt("beats", beats).apply()
                show()
            }
        }
        row.addView(beatsBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(Button(this).apply { text = "Tap tempo"; setOnClickListener { tapped() } }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        startBtn = Button(this).apply { textSize = 22f; setOnClickListener { if (running) stop() else start() } }
        box.addView(startBtn, LinearLayout.LayoutParams(MATCH_PARENT, dp(72)).apply { topMargin = dp(6) })
        show()
        return box
    }

    private fun setBpm(b: Int) {
        val next = clampBpm(b)
        if (next == bpm) return
        if (running) {
            // Keep the beat: the next click stays where it is, and the new tempo applies from there.
            anchor = clickAt(anchor, n, beatMs(bpm.toDouble()))
            n = 0
            handler.removeCallbacks(click)
            handler.postAtTime(click, anchor)
        }
        bpm = next
        store().edit().putInt("bpm", bpm).apply()
        show()
    }

    private fun tapped() {
        val now = SystemClock.uptimeMillis()
        if (taps.isNotEmpty() && now - taps.last() > 2000) taps.clear()
        taps.add(now)
        while (taps.size > 8) taps.removeAt(0)
        tapTempo(taps)?.let { setBpm(Math.round(it).toInt()) }
        if (taps.size == 1) nameView.text = "Keep tapping in time…"
    }

    private fun start() {
        running = true
        n = 0
        beat = 0
        anchor = SystemClock.uptimeMillis() + 60
        handler.removeCallbacks(click)
        handler.postAtTime(click, anchor)
        // The screen stays on while the metronome plays.
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        show()
    }

    private fun stop() {
        running = false
        handler.removeCallbacks(click)
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        dots.current = -1
        show()
    }

    private fun show() {
        bpmView.text = "$bpm BPM"
        nameView.text = tempoName(bpm.toDouble())
        beatsBtn.text = "$beats beats a bar"
        dots.beats = beats
        startBtn.text = if (running) "Stop" else "Start"
    }

    override fun onResume() {
        super.onResume()
        tone = try { ToneGenerator(AudioManager.STREAM_MUSIC, 90) } catch (e: RuntimeException) { null }
    }

    override fun onPause() {
        super.onPause()
        stop()
        tone?.release(); tone = null
    }

    override fun onReset() {
        stop()
        store().edit().clear().apply()
    }
}
