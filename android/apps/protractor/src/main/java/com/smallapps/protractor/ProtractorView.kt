package com.smallapps.protractor

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.TypedValue
import android.view.MotionEvent
import android.view.View

/** A full-circle protractor: drag either arm with a finger; the angle between the arms is reported. */
class ProtractorView(context: Context) : View(context) {
    var armA = 0.0
    var armB = 60.0
    var onChange: (() -> Unit)? = null
    private var dragging = 0

    private fun px(dp: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, dp, resources.displayMetrics)
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#1D2433"); strokeWidth = px(1f); style = Paint.Style.STROKE }
    private val label = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#5D6679"); textAlign = Paint.Align.CENTER
        textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 11f, resources.displayMetrics)
    }
    private val arm = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#3554D1"); strokeWidth = px(2.5f); style = Paint.Style.STROKE }
    private val armFill = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#3554D1"); style = Paint.Style.FILL }
    private val sweep = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#333554D1"); style = Paint.Style.FILL }
    private val oval = RectF()

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val w = MeasureSpec.getSize(widthMeasureSpec)
        setMeasuredDimension(w, w)
    }

    private fun radius() = minOf(width, height) / 2f - px(6f)

    override fun onDraw(canvas: Canvas) {
        val cx = width / 2f
        val cy = height / 2f
        val r = radius()
        if (r <= 0) return
        canvas.drawCircle(cx, cy, r, ink)
        for (d in 0 until 360) {
            val len = when { d % 10 == 0 -> px(14f); d % 5 == 0 -> px(9f); else -> px(5f) }
            val rad = Math.toRadians(d.toDouble())
            val c = Math.cos(rad).toFloat(); val s = Math.sin(rad).toFloat()
            canvas.drawLine(cx + r * c, cy - r * s, cx + (r - len) * c, cy - (r - len) * s, ink)
        }
        val lr = r - px(28f)
        for (d in 0 until 360 step 30) {
            val rad = Math.toRadians(d.toDouble())
            canvas.drawText("$d", cx + lr * Math.cos(rad).toFloat(), cy - lr * Math.sin(rad).toFloat() + label.textSize / 3, label)
        }
        // Shade the smaller angle between the arms.
        val start = -armA.toFloat()
        var sweepDeg = (-(armB - armA)).toFloat()
        if (sweepDeg > 180f) sweepDeg -= 360f
        if (sweepDeg < -180f) sweepDeg += 360f
        val sr = r * 0.35f
        oval.set(cx - sr, cy - sr, cx + sr, cy + sr)
        canvas.drawArc(oval, start, sweepDeg, true, sweep)
        for (a in listOf(armA, armB)) {
            val rad = Math.toRadians(a)
            val ex = cx + r * Math.cos(rad).toFloat(); val ey = cy - r * Math.sin(rad).toFloat()
            canvas.drawLine(cx, cy, ex, ey, arm)
            canvas.drawCircle(cx + (r - px(40f)) * Math.cos(rad).toFloat(), cy - (r - px(40f)) * Math.sin(rad).toFloat(), px(9f), armFill)
        }
        canvas.drawCircle(cx, cy, px(4f), armFill)
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        val a = armAngle(width / 2.0, height / 2.0, e.x.toDouble(), e.y.toDouble())
        when (e.action) {
            MotionEvent.ACTION_DOWN -> {
                parent?.requestDisallowInterceptTouchEvent(true)
                dragging = nearerArm(armA, armB, a)
            }
            MotionEvent.ACTION_UP -> {
                parent?.requestDisallowInterceptTouchEvent(false)
                performClick()
            }
            MotionEvent.ACTION_CANCEL -> parent?.requestDisallowInterceptTouchEvent(false)
        }
        if (dragging == 0) armA = a else armB = a
        onChange?.invoke()
        invalidate()
        return true
    }

    override fun performClick(): Boolean = super.performClick()
}
