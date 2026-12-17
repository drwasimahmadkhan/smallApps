package com.smallapps.ruler

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.util.TypedValue
import android.view.View

/** A ruler down the screen: centimetres on the left edge, inches on the right, zero at the top line. */
class RulerView(context: Context) : View(context) {
    var pxPerMm = 6.3
        set(value) { field = value; requestLayout(); invalidate() }
    var showCard = false
        set(value) { field = value; invalidate() }

    private fun px(dp: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, dp, resources.displayMetrics)
    val zero = px(16f)
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#1D2433"); strokeWidth = px(1f) }
    private val red = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#B42318"); strokeWidth = px(2f) }
    private val label = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#1D2433"); textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 12f, resources.displayMetrics)
    }
    private val labelRight = Paint(label).apply { textAlign = Paint.Align.RIGHT }
    private val cardLabel = Paint(label).apply { color = Color.parseColor("#B42318"); textAlign = Paint.Align.CENTER }
    private val mmLen = floatArrayOf(0f, px(6f), px(10f), px(16f))
    private val inLen = floatArrayOf(px(5f), px(8f), px(11f), px(14f), px(18f))

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val w = MeasureSpec.getSize(widthMeasureSpec)
        val screen = resources.displayMetrics.heightPixels * 0.85f
        val h = minOf(screen, (zero + 300 * pxPerMm + px(16f)).toFloat())
        setMeasuredDimension(w, h.toInt())
    }

    override fun onDraw(canvas: Canvas) {
        val usable = height - zero - label.textSize
        if (usable <= 0) return
        canvas.drawLine(0f, zero, width.toFloat(), zero, line)
        for (t in mmTicks(usable.toDouble(), pxPerMm)) {
            val y = zero + t.at.toFloat()
            canvas.drawLine(0f, y, mmLen[t.size], y, line)
            if (t.label.isNotEmpty()) canvas.drawText(t.label, mmLen[3] + px(4f), y + label.textSize / 3, label)
        }
        val w = width.toFloat()
        for (t in inchTicks(usable.toDouble(), pxPerMm)) {
            val y = zero + t.at.toFloat()
            canvas.drawLine(w - inLen[t.size], y, w, y, line)
            if (t.label.isNotEmpty()) canvas.drawText(t.label, w - inLen[4] - px(4f), y + label.textSize / 3, labelRight)
        }
        canvas.drawText("cm", mmLen[3] + px(4f), zero - px(4f), label)
        canvas.drawText("in", w - inLen[4] - px(4f), zero - px(4f), labelRight)
        if (showCard) {
            val y = zero + (CARD_MM * pxPerMm).toFloat()
            if (y < height - label.textSize) {
                canvas.drawLine(w * 0.2f, y, w * 0.8f, y, red)
                canvas.drawText("card ends here (85.60 mm)", w / 2, y - px(4f), cardLabel)
            }
        }
    }
}
