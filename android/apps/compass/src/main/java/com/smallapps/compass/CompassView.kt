package com.smallapps.compass

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.util.TypedValue
import android.view.View

/** A compass card that turns with the phone: N/E/S/W, a tick every 10°, a fixed index at the top and the target mark. */
class CompassView(context: Context) : View(context) {
    /** True heading of the top of the screen, or null while there is no reading. */
    var headingTrue: Double? = null
        set(value) { field = value; invalidate() }
    /** True bearing of the target, or null for none. */
    var target: Double? = null
        set(value) { field = value; invalidate() }

    private fun px(dp: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, dp, resources.displayMetrics)
    private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#1D2433"); style = Paint.Style.STROKE; strokeWidth = px(2f) }
    private val tick = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#5D6679"); strokeWidth = px(1.5f) }
    private val letter = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#1D2433"); textAlign = Paint.Align.CENTER; isFakeBoldText = true
        textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 18f, resources.displayMetrics)
    }
    private val north = Paint(letter).apply { color = Color.parseColor("#B42318") }
    private val mark = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#3554D1"); style = Paint.Style.FILL }
    private val index = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#B42318"); style = Paint.Style.FILL }
    private val path = Path()
    private val maxSide = px(300f).toInt()

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val w = MeasureSpec.getSize(widthMeasureSpec)
        setMeasuredDimension(w, minOf(w, maxSide))
    }

    override fun onDraw(canvas: Canvas) {
        val cx = width / 2f
        val cy = height / 2f
        val r = minOf(width, height) / 2f - px(14f)
        if (r <= 0) return
        canvas.drawCircle(cx, cy, r, ring)
        // Fixed index: the direction the top of the phone points.
        path.reset(); path.moveTo(cx, cy - r - px(2f)); path.lineTo(cx - px(8f), cy - r - px(13f)); path.lineTo(cx + px(8f), cy - r - px(13f)); path.close()
        canvas.drawPath(path, index)
        val h = headingTrue ?: return
        canvas.save()
        canvas.rotate(-h.toFloat(), cx, cy)
        for (d in 0 until 360 step 10) {
            canvas.save(); canvas.rotate(d.toFloat(), cx, cy)
            canvas.drawLine(cx, cy - r, cx, cy - r + if (d % 30 == 0) px(14f) else px(7f), tick)
            canvas.restore()
        }
        val lr = r - px(16f) - letter.textSize
        for ((i, s) in listOf("N", "E", "S", "W").withIndex()) {
            canvas.save(); canvas.rotate(90f * i, cx, cy)
            canvas.drawText(s, cx, cy - lr + letter.textSize / 2, if (i == 0) north else letter)
            canvas.restore()
        }
        target?.let { t ->
            canvas.save(); canvas.rotate(t.toFloat(), cx, cy)
            path.reset(); path.moveTo(cx, cy - r + px(2f)); path.lineTo(cx - px(9f), cy - r + px(20f)); path.lineTo(cx + px(9f), cy - r + px(20f)); path.close()
            canvas.drawPath(path, mark)
            canvas.drawLine(cx, cy, cx, cy - r + px(20f), mark.apply { strokeWidth = px(3f) })
            canvas.restore()
        }
        canvas.restore()
    }
}
