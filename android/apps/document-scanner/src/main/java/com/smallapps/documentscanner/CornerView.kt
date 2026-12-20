package com.smallapps.documentscanner

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.util.TypedValue
import android.view.MotionEvent
import android.view.View
import kotlin.math.hypot
import kotlin.math.min

/**
 * The photo with the page's four corners drawn on it; each round handle can be dragged. While a handle moves,
 * a round magnifier in the top corner away from the finger shows the spot under it, twice as large.
 * Corners are kept in the photo's own pixels.
 */
class CornerView(context: Context) : View(context) {
    var bitmap: Bitmap? = null
        set(v) { field = v; requestLayout(); invalidate() }
    var corners: MutableList<Pt> = mutableListOf()
        set(v) { field = v; invalidate() }
    var maxHeightPx = 1200
    var brandColor = Color.parseColor("#3554D1")
    var onChanged: (() -> Unit)? = null

    private var active = -1
    private var fingerX = 0f
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val img = Paint(Paint.FILTER_BITMAP_FLAG)

    private fun dp(v: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, resources.displayMetrics)

    // Where the photo is drawn: scale and left offset (it is centred across the view).
    private fun scale(): Float { val b = bitmap ?: return 1f; return min(width.toFloat() / b.width, height.toFloat() / b.height) }
    private fun left(): Float { val b = bitmap ?: return 0f; return (width - b.width * scale()) / 2 }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val w = MeasureSpec.getSize(widthMeasureSpec)
        val b = bitmap
        val h = if (b == null || b.width == 0) 0 else min(maxHeightPx, (w.toLong() * b.height / b.width).toInt())
        setMeasuredDimension(w, h)
    }

    override fun onDraw(canvas: Canvas) {
        val b = bitmap ?: return
        val s = scale(); val ox = left()
        canvas.drawBitmap(b, null, RectF(ox, 0f, ox + b.width * s, b.height * s), img)
        if (corners.size != 4) return
        val path = Path()
        corners.forEachIndexed { i, p -> val x = ox + p.x.toFloat() * s; val y = p.y.toFloat() * s; if (i == 0) path.moveTo(x, y) else path.lineTo(x, y) }
        path.close()
        fill.color = Color.argb(50, Color.red(brandColor), Color.green(brandColor), Color.blue(brandColor))
        canvas.drawPath(path, fill)
        line.color = brandColor; line.strokeWidth = dp(2.5f)
        canvas.drawPath(path, line)
        corners.forEachIndexed { i, p ->
            val x = ox + p.x.toFloat() * s; val y = p.y.toFloat() * s
            fill.color = Color.WHITE; canvas.drawCircle(x, y, dp(11f), fill)
            line.color = if (i == active) Color.parseColor("#B42318") else brandColor
            canvas.drawCircle(x, y, dp(11f), line)
        }
        if (active in 0..3) loupe(canvas, b, s, ox, corners[active])
    }

    private fun loupe(canvas: Canvas, b: Bitmap, s: Float, ox: Float, p: Pt) {
        val r = dp(48f); val m = dp(6f)
        val cx = if (fingerX < width / 2f) width - r - m else r + m
        val cy = r + m
        canvas.save()
        val clip = Path().apply { addCircle(cx, cy, r, Path.Direction.CW) }
        canvas.clipPath(clip)
        val zoom = s * 2
        val left = cx - p.x.toFloat() * zoom; val top = cy - p.y.toFloat() * zoom
        canvas.drawColor(Color.WHITE)
        canvas.drawBitmap(b, null, RectF(left, top, left + b.width * zoom, top + b.height * zoom), img)
        canvas.restore()
        line.color = brandColor; line.strokeWidth = dp(2f)
        canvas.drawCircle(cx, cy, r, line)
        canvas.drawLine(cx - dp(8f), cy, cx + dp(8f), cy, line); canvas.drawLine(cx, cy - dp(8f), cx, cy + dp(8f), line)
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        val b = bitmap ?: return false
        if (corners.size != 4) return false
        val s = scale(); val ox = left()
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                val near = corners.indices.minByOrNull { hypot(ox + corners[it].x * s - e.x, corners[it].y * s - e.y) }!!
                if (hypot(ox + corners[near].x * s - e.x, corners[near].y * s - e.y) > dp(44f)) return false
                active = near; fingerX = e.x
                parent?.requestDisallowInterceptTouchEvent(true)
                invalidate(); return true
            }
            MotionEvent.ACTION_MOVE -> {
                if (active < 0) return false
                fingerX = e.x
                val x = ((e.x - ox) / s).toDouble().coerceIn(0.0, b.width.toDouble())
                val y = (e.y / s).toDouble().coerceIn(0.0, b.height.toDouble())
                corners[active] = Pt(x, y)
                invalidate(); return true
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                if (active < 0) return false
                active = -1
                parent?.requestDisallowInterceptTouchEvent(false)
                invalidate()
                if (e.actionMasked == MotionEvent.ACTION_UP) performClick()
                onChanged?.invoke()
                return true
            }
        }
        return false
    }

    override fun performClick(): Boolean { super.performClick(); return true }
}
