package com.smallapps.magnifier

import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.Num
import com.smallapps.common.OldCamera
import com.smallapps.common.OldCameraMath
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private var asked = false
    private lateinit var cam: OldCamera
    private lateinit var zoomText: TextView
    private lateinit var status: TextView
    private lateinit var refused: LinearLayout
    private lateinit var lightBtn: Button
    private lateinit var freezeBtn: Button
    private lateinit var minus: Button
    private lateinit var plus: Button

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        cam = OldCamera(this) { msg -> status.text = msg }
        cam.maxHeight = dp(420)
        box.addView(cam.view, LinearLayout.LayoutParams(MATCH_PARENT, dp(300)).apply { gravity = Gravity.CENTER_HORIZONTAL })
        val zoomRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setGravity(Gravity.CENTER_VERTICAL) }
        minus = compactButton("−") { step(false) }.apply { textSize = 24f; minHeight = dp(56) }
        plus = compactButton("+") { step(true) }.apply { textSize = 24f; minHeight = dp(56) }
        zoomText = text("1×", 28f, brand, bold = true).apply { gravity = Gravity.CENTER }
        zoomRow.addView(minus, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        zoomRow.addView(zoomText, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        zoomRow.addView(plus, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(zoomRow, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        lightBtn = compactButton("Light on") { toggleLight() }
        freezeBtn = compactButton("Freeze") { toggleFreeze() }
        row.addView(lightBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(freezeBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(compactButton("Use this phone's figures below") { useFigures() },
            LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { gravity = Gravity.CENTER_HORIZONTAL })
        status = text("Hold the phone about 10 to 15 cm above the page. Tap the picture to focus; Freeze holds it still to read.", 14f, muted)
        box.addView(status)
        refused = permissionNotice("The magnifier needs ${Permissions.describe(Permissions.CAMERA)}. The picture stays on the phone: " +
            "nothing is saved or sent. The calculator below works without it.") { requestPermission(Permissions.CAMERA) { begin() } }
        box.addView(refused)
        return box
    }

    private fun begin() {
        if (!onScreen) return
        if (!hasPermission(Permissions.CAMERA)) {
            refused.visibility = View.VISIBLE
            if (!asked) { asked = true; requestPermission(Permissions.CAMERA) { begin() } }
            return
        }
        refused.visibility = View.GONE
        if (cam.open()) {
            // Come back at the zoom used last time.
            val want = store().getInt("zoom", 0)
            cam.setZoom(want)
            showZoom()
            lightBtn.isEnabled = cam.hasTorch
            lightBtn.text = "Light on"
            freezeBtn.text = "Freeze"
            if (cam.zoomRatios.size <= 1) status.text = "This camera has no zoom; move the phone closer to make text bigger (not nearer than it can focus)."
        }
    }

    private fun showZoom() {
        zoomText.text = OldCameraMath.zoomText(cam.zoomRatios[cam.zoomIndex])
        minus.isEnabled = cam.zoomIndex > 0
        plus.isEnabled = cam.zoomIndex < cam.zoomRatios.size - 1
    }

    private fun step(up: Boolean) {
        if (!cam.isOpen) return
        cam.setZoom(nextZoom(cam.zoomRatios, cam.zoomIndex, up))
        store().edit().putInt("zoom", cam.zoomIndex).apply()
        showZoom()
    }

    private fun toggleLight() {
        if (!cam.isOpen) return
        if (!cam.torch(!cam.torchOn)) { Toast.makeText(this, "The light could not be switched on.", Toast.LENGTH_SHORT).show(); return }
        lightBtn.text = if (cam.torchOn) "Light off" else "Light on"
    }

    private fun toggleFreeze() {
        if (!cam.isOpen) return
        cam.freeze(!cam.frozen)
        freezeBtn.text = if (cam.frozen) "Live" else "Freeze"
    }

    /** Fills the calculator with the camera's zoom and view angle and the picture's width on this screen. */
    private fun useFigures() {
        if (!cam.isOpen || cam.view.width <= 0) { Toast.makeText(this, "Open the camera first.", Toast.LENGTH_SHORT).show(); return }
        // Turned 90 or 270 degrees, the short side of the camera frame runs across the screen.
        val sideways = cam.turn == 90 || cam.turn == 270
        val angle = (if (sideways) cam.narrowAngle else cam.wideAngle).toDouble()
        if (angle in 10.0..120.0) setField("angle", Num.fmt(angle, 0))
        else Toast.makeText(this, "This camera does not report its view angle; the typed one is kept.", Toast.LENGTH_LONG).show()
        setField("zoom", Num.fmtSmart(Num.round(cam.zoomRatios[cam.zoomIndex] / 100.0, 1)))
        val mm = try { screenMm(cam.view.width, resources.displayMetrics.xdpi) } catch (e: Exception) { 0.0 }
        if (mm >= 20) setField("screen", Num.fmt(mm, 0))
    }

    override fun onResume() {
        super.onResume()
        begin()
    }

    override fun onPause() {
        super.onPause()
        // The camera (and its light) is let go whenever the app leaves the screen.
        cam.release()
        lightBtn.text = "Light on"
        freezeBtn.text = "Freeze"
    }

    override fun onReset() {
        cam.release()
        store().edit().clear().apply()
    }
}
