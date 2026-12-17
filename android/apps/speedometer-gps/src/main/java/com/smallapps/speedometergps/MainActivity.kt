package com.smallapps.speedometergps

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.Num
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity(), LocationListener {
    private val base = buildSpec()
    private var unit = Units.KMH
    private var limitKmh = 120.0

    // Same fields and results as buildSpec(); the live speed also uses the units and limit typed below.
    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        try { unit = units(v) } catch (e: InputError) { }
        try { limitKmh = Num.parse(v["limit"], "the speed limit", 5.0, 300.0) } catch (e: InputError) { }
        base.compute(v)
    }

    private val ui = Handler(Looper.getMainLooper())
    private val ticker = object : Runnable {
        override fun run() { if (running) { show(); ui.postDelayed(this, 1000) } }
    }
    private var trip = Trip()
    private var running = false
    private var speedMps: Double? = null
    private var accuracyM: Double? = null
    private var lastFixAt = 0L
    private var asked = false
    private var locations: LocationManager? = null

    private lateinit var big: TextView
    private lateinit var sub: TextView
    private lateinit var startBtn: Button
    private lateinit var refused: LinearLayout
    private lateinit var gpsOff: LinearLayout

    override fun liveView(): View {
        val st = store()
        trip = Trip(st.getFloat("distance", 0f).toDouble(), st.getFloat("max", 0f).toDouble(), st.getLong("moving", 0L))
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("—", 48f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        sub = text("", 14f, muted).apply { setPadding(0, dp(4), 0, 0) }
        box.addView(sub)
        refused = permissionNotice("The speedometer needs ${Permissions.describe(Permissions.FINE_LOCATION)}, allowed as \"Precise\". " +
            "Your location stays on the phone: no route is saved or sent. The trip calculator below works without it.") { ask() }
        box.addView(refused)
        gpsOff = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
        gpsOff.addView(text("Location (GPS) is switched off on this phone.", 15f, err))
        gpsOff.addView(compactButton("Open location settings") {
            try { startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)) } catch (e: Exception) { }
        })
        box.addView(gpsOff)
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        startBtn = compactButton("Start") { if (running) stop() else start() }.apply { minHeight = dp(56) }
        row.addView(startBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 2f))
        row.addView(compactButton("Reset trip") { resetTrip() }.apply { minHeight = dp(56) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        box.addView(compactButton("Use this trip in the calculator") { useTrip() },
            LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { gravity = Gravity.CENTER_HORIZONTAL })
        locations = getSystemService(Context.LOCATION_SERVICE) as? LocationManager
        if (locations?.allProviders?.contains(LocationManager.GPS_PROVIDER) != true) {
            locations = null
            sub.text = "This phone has no GPS. The trip calculator below still works."
            startBtn.isEnabled = false
        } else show()
        return box
    }

    private fun ask() {
        requestPermission(Permissions.FINE_LOCATION, listOf(Permissions.COARSE_LOCATION)) { ok -> if (ok) start() else show() }
    }

    private fun start() {
        val lm = locations ?: return
        if (!hasPermission(Permissions.FINE_LOCATION)) {
            refused.visibility = View.VISIBLE
            if (!asked) { asked = true; ask() }
            return
        }
        refused.visibility = View.GONE
        if (running || !onScreen) return
        if (!lm.isProviderEnabled(LocationManager.GPS_PROVIDER)) { gpsOff.visibility = View.VISIBLE; return }
        gpsOff.visibility = View.GONE
        if (!listen(lm)) return
        running = true
        speedMps = null
        lastFixAt = SystemClock.elapsedRealtime()
        keepScreenOn(true)
        ui.removeCallbacks(ticker)
        ui.post(ticker)
    }

    @SuppressLint("MissingPermission") // checked with hasPermission (through reflection) just before
    private fun listen(lm: LocationManager): Boolean = try {
        lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1000L, 0f, this)
        true
    } catch (e: SecurityException) {
        refused.visibility = View.VISIBLE; false
    } catch (e: Exception) {
        sub.text = "The GPS could not be started."; false
    }

    private fun stop() {
        locations?.removeUpdates(this)
        running = false
        trip.pause()
        speedMps = null
        ui.removeCallbacks(ticker)
        keepScreenOn(false)
        save()
        show()
    }

    private fun resetTrip() {
        trip = Trip()
        save()
        show()
    }

    private fun useTrip() {
        if (trip.distanceM < 100 || trip.movingMs < 60_000) { sub.text = "Drive at least 100 m and a minute first."; return }
        setField("distance", Num.fmtSmart(Num.round(trip.distanceM / 1000, 2)))
        setField("time", Math.round(trip.movingMs / 60_000.0).coerceAtLeast(1).toString())
    }

    override fun onLocationChanged(location: Location) {
        val fix = Fix(location.latitude, location.longitude, SystemClock.elapsedRealtime(),
            if (location.hasSpeed()) location.speed.toDouble() else null, if (location.hasAccuracy()) location.accuracy.toDouble() else null)
        accuracyM = fix.accuracyM
        val s = trip.add(fix)
        if (s != null) { speedMps = s; lastFixAt = fix.timeMs }
        show()
    }

    override fun onProviderDisabled(provider: String) { if (running) { stop(); gpsOff.visibility = View.VISIBLE } }
    override fun onProviderEnabled(provider: String) { gpsOff.visibility = View.GONE }
    @Deprecated("Needed below Android 10")
    override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}

    private fun show() {
        val f = unit.factor
        val stale = running && SystemClock.elapsedRealtime() - lastFixAt > 5000
        val s = speedMps
        big.text = when {
            !running -> "— ${unit.label}"
            s == null || stale -> "… ${unit.label}"
            else -> "${Num.fmt(s * f, if (unit == Units.MS) 1 else 0)} ${unit.label}"
        }
        big.setTextColor(if (running && s != null && !stale && s * 3.6 > limitKmh + 0.5) err else brand)
        val lines = ArrayList<String>()
        lines += when {
            !running && locations == null -> "This phone has no GPS."
            !running -> "Press Start, outdoors or by a window. The first GPS fix can take a minute."
            s == null || stale -> "Waiting for GPS… (needs a clear view of the sky)"
            s * 3.6 > limitKmh + 0.5 -> "Over the ${Num.fmtSmart(limitKmh)} km/h limit"
            else -> "GPS accuracy ±${accuracyM?.let { Num.fmt(it, 0) } ?: "?"} m"
        }
        val dist = trip.distanceM / 1000
        lines += "Trip ${Num.fmt(if (unit == Units.MPH) dist / 1.609344 else dist, 2)} ${if (unit == Units.MPH) "mi" else "km"} · " +
            "moving ${clock(trip.movingMs)}"
        lines += "Max ${Num.fmt(trip.maxMps * f, 0)} · average while moving ${Num.fmt(trip.averageMps * f, 0)} ${unit.label}"
        sub.text = lines.joinToString("\n")
        startBtn.text = if (running) "Stop" else if (trip.distanceM > 0 || trip.movingMs > 0) "Continue" else "Start"
    }

    private fun save() {
        store().edit().putFloat("distance", trip.distanceM.toFloat()).putFloat("max", trip.maxMps.toFloat())
            .putLong("moving", trip.movingMs).apply()
    }

    override fun onResume() {
        super.onResume()
        // Back from the phone's settings: the warnings may no longer apply.
        val lm = locations ?: return
        if (lm.isProviderEnabled(LocationManager.GPS_PROVIDER)) gpsOff.visibility = View.GONE
        if (hasPermission(Permissions.FINE_LOCATION)) refused.visibility = View.GONE
    }

    override fun onPause() {
        super.onPause()
        // Nothing runs in the background: leaving the screen stops the GPS and pauses the trip.
        if (running) stop() else save()
    }

    override fun onReset() {
        locations?.removeUpdates(this)
        running = false
        ui.removeCallbacksAndMessages(null)
        keepScreenOn(false)
        store().edit().clear().apply()
    }
}
