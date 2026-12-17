package com.smallapps.spiritlevel

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.TypedValue
import android.view.View

/** A round bubble vial when the phone lies flat, a straight tube when it stands on an edge. */
class LevelView(context: Context) : View(context) {
    var flat = true
    var xDeg = 0.0
    var yDeg = 0.0
    var edgeDeg = 0.0
    var level = false
    var ready = false

    private fun px(dp: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, dp, resources.displayMetrics)
    private val vial = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#EEF6E4"); style = Paint.Style.FILL }
    private val rim = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#5D6679"); style = Paint.Style.STROKE; strokeWidth = px(2f) }
    private val bubbleOk = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#2E9E44"); style = Paint.Style.FILL }
    private val bubbleOff = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#D9A21B"); style = Paint.Style.FILL }
    private val rect = RectF()
    private val maxSide = px(260f).toInt()

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val w = MeasureSpec.getSize(widthMeasureSpec)
        setMeasuredDimension(w, minOf(w, maxSide))
    }

    override fun onDraw(canvas: Canvas) {
        val cx = width / 2f
        val cy = height / 2f
        val b = px(14f)
        val paint = if (level) bubbleOk else bubbleOff
        if (flat) {
            val r = minOf(width, height) / 2f - px(4f)
            canvas.drawCircle(cx, cy, r, vial)
            canvas.drawCircle(cx, cy, r, rim)
            canvas.drawCircle(cx, cy, px(18f), rim)
            if (!ready) return
            val (dx, dy) = bubble(xDeg, yDeg, 10.0, (r - b).toDouble())
            canvas.drawCircle(cx + dx.toFloat(), cy + dy.toFloat(), b, paint)
        } else {
            val half = width / 2f - px(8f)
            rect.set(cx - half, cy - px(22f), cx + half, cy + px(22f))
            canvas.drawRoundRect(rect, px(22f), px(22f), vial)
            canvas.drawRoundRect(rect, px(22f), px(22f), rim)
            canvas.drawLine(cx - px(20f), cy - px(22f), cx - px(20f), cy + px(22f), rim)
            canvas.drawLine(cx + px(20f), cy - px(22f), cx + px(20f), cy + px(22f), rim)
            if (!ready) return
            // The bubble rises to the high end: right end low (negative) -> bubble moves left.
            val dx = (edgeDeg / 10.0).coerceIn(-1.0, 1.0) * (half - b - px(4f))
            canvas.drawCircle(cx + dx.toFloat(), cy, b, paint)
        }
    }
}
