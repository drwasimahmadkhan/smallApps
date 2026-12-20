package com.smallapps.pdfviewerlite

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import kotlin.math.abs

/**
 * One rendered page. Pinch to zoom: while the fingers move the picture is stretched as it is, and when they lift
 * [onZoom] gets the new zoom factor so the page can be drawn again sharply. A tap on the left or right third
 * calls [onTap] with -1 or +1 (previous or next page).
 */
class PageView(context: Context) : View(context) {
    var bitmap: Bitmap? = null
        set(v) { field = v; pinch = 1f; requestLayout(); invalidate() }
    var onZoom: ((Float) -> Unit)? = null
    var onTap: ((Int) -> Unit)? = null

    private var pinch = 1f
    private var scaling = false
    private var downX = 0f
    private var downY = 0f
    private var moved = false
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)
    private val detector = ScaleGestureDetector(context, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
        override fun onScaleBegin(d: ScaleGestureDetector): Boolean { scaling = true; parent?.requestDisallowInterceptTouchEvent(true); return true }
        override fun onScale(d: ScaleGestureDetector): Boolean { pinch = (pinch * d.scaleFactor).coerceIn(0.25f, 4f); invalidate(); return true }
        override fun onScaleEnd(d: ScaleGestureDetector) { val f = pinch; onZoom?.invoke(f) }
    })

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val b = bitmap
        if (b == null) setMeasuredDimension(MeasureSpec.getSize(widthMeasureSpec), 0) else setMeasuredDimension(b.width, b.height)
    }

    override fun onDraw(canvas: Canvas) {
        val b = bitmap ?: return
        canvas.drawColor(Color.WHITE)
        canvas.drawBitmap(b, null, RectF(0f, 0f, b.width * pinch, b.height * pinch), paint)
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (bitmap == null) return false
        detector.onTouchEvent(e)
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> { downX = e.x; downY = e.y; moved = false; scaling = false }
            MotionEvent.ACTION_MOVE -> if (abs(e.x - downX) > 24 || abs(e.y - downY) > 24) moved = true
            MotionEvent.ACTION_UP -> {
                if (!scaling && !moved) {
                    performClick()
                    val third = width / 3f
                    // The left or right third of what is on screen (the page may be wider than the screen when zoomed).
                    val visibleLeft = (parent as? View)?.scrollX?.toFloat() ?: 0f
                    val visibleW = (parent as? View)?.width?.toFloat()?.takeIf { it > 0 } ?: width.toFloat()
                    val x = e.x - visibleLeft
                    if (third > 0) when { x < visibleW / 3 -> onTap?.invoke(-1); x > visibleW * 2 / 3 -> onTap?.invoke(1) }
                }
                parent?.requestDisallowInterceptTouchEvent(false)
            }
        }
        return true
    }

    override fun performClick(): Boolean { super.performClick(); return true }
}
