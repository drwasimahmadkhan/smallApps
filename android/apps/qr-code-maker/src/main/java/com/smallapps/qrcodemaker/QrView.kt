package com.smallapps.qrcodemaker

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.util.TypedValue
import android.view.View

/** Draws a [QrCode] as black squares on white, with the 4-square quiet zone scanners need. */
class QrView(context: Context) : View(context) {
    var code: QrCode? = null
        set(value) { field = value; invalidate() }

    private val paint = Paint().apply { color = Color.BLACK; style = Paint.Style.FILL }
    private val maxSide = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, 360f, resources.displayMetrics).toInt()

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val w = MeasureSpec.getSize(widthMeasureSpec)
        setMeasuredDimension(w, minOf(w, maxSide))
    }

    override fun onDraw(canvas: Canvas) {
        val side = minOf(width, height)
        val c = code
        if (c == null) { canvas.drawColor(Color.TRANSPARENT); return }
        val n = c.size + 8
        val cell = maxOf(1, side / n)
        val full = cell * n
        val x0 = (width - full) / 2
        val y0 = (height - full) / 2
        paint.color = Color.WHITE
        canvas.drawRect(x0.toFloat(), y0.toFloat(), (x0 + full).toFloat(), (y0 + full).toFloat(), paint)
        paint.color = Color.BLACK
        for (y in 0 until c.size) for (x in 0 until c.size) {
            if (!c.dark[y][x]) continue
            val l = x0 + (x + 4) * cell
            val t = y0 + (y + 4) * cell
            canvas.drawRect(l.toFloat(), t.toFloat(), (l + cell).toFloat(), (t + cell).toFloat(), paint)
        }
    }
}
