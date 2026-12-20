package com.smallapps.waterreminder

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.LinearLayout
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.Num
import com.smallapps.common.ReminderActivity
import com.smallapps.common.ReminderPlan
import java.time.LocalDate
import kotlin.math.ceil
import kotlin.math.min

/** A progress ring with a big line and a small line inside; text shrinks to fit inside the ring on small screens. */
class ProgressRing(context: Context) : View(context) {
    var fraction = 0.0
        set(v) { field = v.coerceIn(0.0, 1.0); invalidate() }
    var big = ""
        set(v) { field = v; invalidate() }
    var small = ""
        set(v) { field = v; invalidate() }
    var ringColor = Color.BLUE
    var trackColor = Color.LTGRAY
    var bigColor = Color.BLACK
    var smallColor = Color.GRAY
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val box = RectF()

    private fun fit(s: String, size: Float, maxWidth: Float) {
        paint.textSize = size
        val w = paint.measureText(s)
        if (w > maxWidth && w > 0) paint.textSize = size * maxWidth / w
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val size = min(width, height).toFloat()
        if (size <= 0) return
        val stroke = size * 0.09f
        val r = size / 2 - stroke / 2 - 2
        val cx = width / 2f
        val cy = height / 2f
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = stroke
        paint.strokeCap = Paint.Cap.ROUND
        paint.color = trackColor
        canvas.drawCircle(cx, cy, r, paint)
        if (fraction > 0) {
            paint.color = ringColor
            box.set(cx - r, cy - r, cx + r, cy + r)
            canvas.drawArc(box, -90f, (360 * fraction).toFloat(), false, paint)
        }
        paint.style = Paint.Style.FILL
        paint.textAlign = Paint.Align.CENTER
        val inner = (r - stroke / 2) * 1.5f
        paint.isFakeBoldText = true
        paint.color = bigColor
        fit(big, size * 0.2f, inner)
        val bigSize = paint.textSize
        canvas.drawText(big, cx, cy + bigSize * 0.2f, paint)
        paint.isFakeBoldText = false
        paint.color = smallColor
        fit(small, size * 0.08f, inner * 0.9f)
        canvas.drawText(small, cx, cy + bigSize * 0.2f + paint.textSize * 1.6f, paint)
    }
}

class MainActivity : ReminderActivity() {
    private var ring: ProgressRing? = null

    override val spec = withReminders(buildSpec()).let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> showRing(v); s.compute(v) }
    }

    override fun reminderPlans(values: Map<String, String>): List<ReminderPlan> = waterPlans(values)

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        ring = ProgressRing(this).apply { ringColor = brand; trackColor = brandSoft; bigColor = ink; smallColor = muted }
        box.addView(ring, LinearLayout.LayoutParams(MATCH_PARENT, dp(180)))
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setGravity(Gravity.CENTER) }
        row.addView(compactButton("+1 glass") { add(1.0) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1.3f))
        row.addView(compactButton("+½ glass") { add(0.5) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1.3f))
        row.addView(compactButton("−1") { add(-1.0) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6); bottomMargin = dp(10) })
        box.addView(reminderPanel())
        return box
    }

    private fun showRing(v: Map<String, String>) {
        val r = ring ?: return
        try {
            val s = readSettings(v)
            r.fraction = ringFraction(s.drunkMl, s.goalMl)
            r.big = Num.pct(s.drunkMl / s.goalMl * 100, 0)
            r.small = "${Num.fmtSmart(s.drunkGlasses)} of ${Num.fmt(ceil(s.goalMl / s.glassMl), 0)} glasses"
        } catch (e: InputError) {
            r.fraction = 0.0
            r.big = "—"
            r.small = "Check the form below"
        }
    }

    private fun drunk(): Double = try {
        Num.parse(currentValues()["drunk"], "glasses drunk today", min = 0.0, max = 100.0)
    } catch (e: InputError) { 0.0 }

    /** A new day starts the count again at 0. */
    private fun rollover() {
        val today = LocalDate.now().toString()
        if (store().getString("day", null) == today) return
        store().edit().putString("day", today).apply()
        if (drunk() != 0.0) setField("drunk", "0")
    }

    private fun add(glasses: Double) {
        rollover()
        setField("drunk", Num.fmtSmart((drunk() + glasses).coerceIn(0.0, 100.0)))
    }

    override fun onResume() {
        super.onResume()
        rollover()
    }

    override fun onReset() {
        super.onReset()
        store().edit().clear().apply()
    }
}
