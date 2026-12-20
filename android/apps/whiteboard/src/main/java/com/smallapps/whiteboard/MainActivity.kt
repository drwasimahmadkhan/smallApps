package com.smallapps.whiteboard

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.net.Uri
import android.provider.MediaStore
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.SpecActivity

/** The board: draws with a finger; strokes are kept in board units (1/10,000 of its width). */
class BoardView(context: Context) : View(context) {
    val strokes = ArrayList<Stroke>()
    var pen = 0
    var thick = false
    var onFull: () -> Unit = {}
    private var live: ArrayList<Pair<Int, Int>>? = null
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }

    private fun penWidth(): Int = when { pen == PENS.size - 1 -> 600; thick -> 200; else -> 80 }

    private fun toUnits(x: Float, y: Float): Pair<Int, Int> {
        // Kept on the board even when the finger slides past its edge.
        val w = maxOf(1, width).toFloat()
        return Math.round(x.coerceIn(0f, w) / w * UNIT) to Math.round(y.coerceIn(0f, height.toFloat()) / w * UNIT)
    }

    fun points(): Int = strokes.sumOf { it.points.size }

    /** Draws every stroke on [canvas] for a board [w] pixels wide. */
    fun paintAll(canvas: Canvas, w: Int) {
        canvas.drawColor(Color.WHITE)
        strokes.forEach { drawStroke(canvas, it, w) }
        live?.let { drawStroke(canvas, Stroke(pen, penWidth(), it), w) }
    }

    private fun drawStroke(canvas: Canvas, s: Stroke, w: Int) {
        val k = w.toFloat() / UNIT
        val pts = s.points.map { it.first * k to it.second * k }
        if (pts.isEmpty()) return
        paint.color = PENS[s.pen].second
        paint.strokeWidth = maxOf(1f, s.width * k)
        val path = Path()
        path.moveTo(pts[0].first, pts[0].second)
        if (pts.size == 1) path.lineTo(pts[0].first + 0.1f, pts[0].second) // a dot
        smooth(pts).forEach { (c, e) -> path.quadTo(c.first, c.second, e.first, e.second) }
        canvas.drawPath(path, paint)
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        paintAll(canvas, width)
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                // Keep the page from scrolling while drawing on the board.
                parent?.requestDisallowInterceptTouchEvent(true)
                if (points() >= MAX_POINTS) { onFull(); return false }
                live = arrayListOf(toUnits(event.x, event.y))
            }
            MotionEvent.ACTION_MOVE -> {
                val l = live ?: return true
                if (l.size > 4000) return true // one very long stroke stops growing
                for (h in 0 until event.historySize) l.add(toUnits(event.getHistoricalX(h), event.getHistoricalY(h)))
                l.add(toUnits(event.x, event.y))
            }
            MotionEvent.ACTION_UP -> {
                live?.let { strokes.add(Stroke(pen, penWidth(), simplify(it, 15.0))) }
                live = null
                parent?.requestDisallowInterceptTouchEvent(false)
                performClick()
            }
            MotionEvent.ACTION_CANCEL -> { live = null; parent?.requestDisallowInterceptTouchEvent(false) }
        }
        invalidate()
        return true
    }

    override fun performClick(): Boolean = super.performClick()
}

class MainActivity : SpecActivity() {
    /** The form's latest values, for Share notes. */
    private var form: Map<String, String> = emptyMap()

    override val spec: AppSpec = buildSpec().let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> form = v; s.compute(v) }
    }

    private lateinit var board: BoardView
    private lateinit var penView: TextView
    private val penButtons = ArrayList<Button>()

    private fun Button.compact() = apply { minWidth = 0; minimumWidth = 0; setPadding(dp(2), paddingTop, dp(2), paddingBottom) }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        board = BoardView(this).apply {
            onFull = { Toast.makeText(this@MainActivity, "The board is full. Undo or clear some strokes.", Toast.LENGTH_LONG).show() }
            strokes.addAll(try { decode(store().getString("board", "")) } catch (e: InputError) { emptyList() })
            pen = store().getInt("pen", 0).coerceIn(0, PENS.size - 1)
            thick = store().getBoolean("thick", false)
            background = rounded(Color.WHITE)
        }
        box.addView(board, LinearLayout.LayoutParams(MATCH_PARENT, dp(340)))
        val pens = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        PENS.forEachIndexed { i, (name, colour) ->
            val b = Button(this).compact().apply {
                text = name
                textSize = 12f
                setTextColor(if (i == PENS.size - 1) ink else colour)
                setOnClickListener { board.pen = i; showPen() }
            }
            penButtons.add(b)
            pens.addView(b, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        }
        box.addView(pens, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        val tools = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun tool(label: String, click: () -> Unit) = Button(this).compact().apply {
            text = label
            textSize = 12f
            setOnClickListener { click() }
            tools.addView(this, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        }
        tool("Thin / thick") { board.thick = !board.thick; showPen() }
        tool("Undo") { if (board.strokes.isNotEmpty()) { board.strokes.removeAt(board.strokes.size - 1); board.invalidate(); saveBoard() } }
        tool("Clear") { Toast.makeText(this, "Hold Clear to wipe the board", Toast.LENGTH_SHORT).show() }
            .setOnLongClickListener { board.strokes.clear(); board.invalidate(); saveBoard(); true }
        box.addView(tools, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val share = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        share.addView(Button(this).compact().apply { text = "Share drawing"; setOnClickListener { shareDrawing() } },
            LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        share.addView(Button(this).compact().apply { text = "Share notes"; setOnClickListener { shareNotes() } },
            LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(share, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        penView = text("", 12f, muted)
        box.addView(penView)
        showPen()
        return box
    }

    private fun showPen() {
        penButtons.forEachIndexed { i, b -> b.isEnabled = i != board.pen }
        penView.text = "Pen: ${PENS[board.pen].first}, ${if (board.thick && board.pen != PENS.size - 1) "thick" else if (board.pen == PENS.size - 1) "wide" else "thin"}. Draw with one finger; the board is saved on this phone."
    }

    private fun saveBoard() {
        store().edit().putString("board", encode(board.strokes)).putInt("pen", board.pen).putBoolean("thick", board.thick).apply()
    }

    private fun shareDrawing() {
        if (board.strokes.isEmpty() || board.width == 0) {
            Toast.makeText(this, "Draw something first", Toast.LENGTH_SHORT).show(); return
        }
        try {
            val bmp = Bitmap.createBitmap(board.width, board.height, Bitmap.Config.ARGB_8888)
            board.paintAll(Canvas(bmp), board.width)
            val url = MediaStore.Images.Media.insertImage(contentResolver, bmp, "Whiteboard", "Drawn in Whiteboard")
                ?: throw IllegalStateException("not saved")
            val send = Intent(Intent.ACTION_SEND).apply {
                type = "image/*"
                putExtra(Intent.EXTRA_STREAM, Uri.parse(url))
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            startActivity(Intent.createChooser(send, "Share drawing"))
            Toast.makeText(this, "Saved to your Pictures", Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            Toast.makeText(this, "This phone did not let the app save the picture. Take a screenshot to share the board.", Toast.LENGTH_LONG).show()
        }
    }

    private fun shareNotes() {
        val text = try { spec.compute(form.ifEmpty { spec.defaults() }).text.orEmpty() } catch (e: InputError) { "" }
        if (text.isBlank()) {
            Toast.makeText(this, "Fix the notes below first", Toast.LENGTH_SHORT).show(); return
        }
        val send = Intent(Intent.ACTION_SEND).apply { type = "text/plain"; putExtra(Intent.EXTRA_TEXT, text) }
        try {
            startActivity(Intent.createChooser(send, "Share notes"))
        } catch (e: Exception) {
            Toast.makeText(this, "No app to share with. Use Copy result instead.", Toast.LENGTH_SHORT).show()
        }
    }

    override fun onPause() {
        super.onPause()
        saveBoard()
    }

    override fun onReset() {
        board.strokes.clear()
        store().edit().clear().apply()
    }
}
