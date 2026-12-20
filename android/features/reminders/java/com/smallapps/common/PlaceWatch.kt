package com.smallapps.common

import android.annotation.SuppressLint
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build

/**
 * Arrival reminders at saved places, for an app with the shared reminders feature (the geometry and the arrival rule are in
 * [PlaceAlerts], pure and tested). Nothing is sent anywhere: places, states and the arrival log stay in this app's storage.
 *
 * Two modes, shown plainly in the app:
 *  - [MODE_OPEN]: the app watches the position itself (GPS / network fixes passed to [observe]) only while its screen is open.
 *  - [MODE_CLOSED]: also while the app is closed, through Android's own proximity alerts (LocationManager.addProximityAlert,
 *    no Google Play services needed). Each place gets two alerts on [ReminderReceiver]: one at its radius (coming in = arrival)
 *    and one at the radius plus the margin (going out = ready for the next arrival). On Android 10+ this needs the
 *    "Allow all the time" location permission; without it the app falls back to [MODE_OPEN]. Android checks the position
 *    only every few minutes for a closed app, so a reminder can come a few minutes after you arrive.
 * Android forgets proximity alerts when the phone restarts; [restore] sets them again (from ReminderRestartReceiver).
 */
object PlaceWatch {
    const val ACTION_PLACE = "com.smallapps.common.PLACE"
    const val MODE_OFF = "off"
    const val MODE_OPEN = "open"
    const val MODE_CLOSED = "closed"
    const val BACKGROUND_LOCATION = "android.permission.ACCESS_BACKGROUND_LOCATION"
    private const val PREFS = "places"
    private const val ALERT_BASE = 7500 // two alerts a place: 7500 to 7539
    private const val NOTIFY_BASE = 7600

    private fun prefs(c: Context): SharedPreferences = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun mode(c: Context): String = prefs(c).getString("mode", MODE_OFF) ?: MODE_OFF
    fun places(c: Context): List<SavedPlace> = PlaceAlerts.decode(prefs(c).getString("places", null))
    fun gapMinutes(c: Context): Int = prefs(c).getInt("gap", 60)
    fun log(c: Context): String = prefs(c).getString("log", "") ?: ""
    fun clearLog(c: Context) { prefs(c).edit().remove("log").commit() }

    /** Whether this app holds [name]; through reflection because the local check compiles against old API stubs. */
    fun granted(c: Context, name: String): Boolean = try {
        Context::class.java.getMethod("checkSelfPermission", String::class.java).invoke(c, name) == PackageManager.PERMISSION_GRANTED
    } catch (e: Exception) {
        c.checkCallingOrSelfPermission(name) == PackageManager.PERMISSION_GRANTED
    }

    fun hasFine(c: Context): Boolean = granted(c, Permissions.FINE_LOCATION)

    /** Whether location may be used while the app is closed: before Android 10 that comes with location itself. */
    fun hasBackground(c: Context): Boolean = hasFine(c) && (Build.VERSION.SDK_INT < 29 || granted(c, BACKGROUND_LOCATION))

    private fun stateOf(c: Context, p: SavedPlace): PlaceState? {
        val s = prefs(c).getString("state." + PlaceAlerts.key(p), null) ?: return null
        return try {
            val f = s.split(",")
            PlaceState(f[0] == "1", f[1].toLong())
        } catch (e: Exception) { null }
    }

    private fun putState(e: SharedPreferences.Editor, p: SavedPlace, s: PlaceState) {
        e.putString("state." + PlaceAlerts.key(p), (if (s.armed) "1," else "0,") + s.lastArrivalMs)
    }

    /**
     * Saves the places and the minimum gap (minutes) from the form. States of places no longer in the list are dropped; while
     * alerts are set for the closed app they are set again for the new list.
     */
    fun update(c: Context, places: List<SavedPlace>, gapMinutes: Int) {
        val p = prefs(c)
        val text = PlaceAlerts.encode(places)
        if (text == p.getString("places", null) && gapMinutes == p.getInt("gap", -1)) return
        val keep = places.map { "state." + PlaceAlerts.key(it) }.toSet()
        val e = p.edit().putString("places", text).putInt("gap", gapMinutes)
        p.all.keys.filter { it.startsWith("state.") && it !in keep }.forEach { e.remove(it) }
        e.commit()
        if (mode(c) == MODE_CLOSED && !register(c)) p.edit().putString("mode", MODE_OPEN).commit()
    }

    /**
     * Starts watching in [mode] ([MODE_OPEN] or [MODE_CLOSED]). [zones], when the position is known, says where you are for each
     * place, so a place you are already at does not remind you until you have left it. Returns the mode really in use:
     * [MODE_OPEN] when alerts for the closed app could not be set (no permission).
     */
    fun start(c: Context, mode: String, zones: List<PlaceZone?>? = null): String {
        val list = places(c)
        val e = prefs(c).edit()
        if (zones != null) list.forEachIndexed { i, pl -> zones.getOrNull(i)?.let { z -> putState(e, pl, PlaceAlerts.initial(z)) } }
        e.putString("mode", mode).commit()
        if (mode == MODE_CLOSED && !register(c)) {
            prefs(c).edit().putString("mode", MODE_OPEN).commit()
            return MODE_OPEN
        }
        if (mode != MODE_CLOSED) unregisterAll(c)
        return mode
    }

    /** Stops watching: every proximity alert is removed. */
    fun stop(c: Context) {
        unregisterAll(c)
        prefs(c).edit().putString("mode", MODE_OFF).commit()
    }

    /** After a restart or an app update: alerts for the closed app are set again, or the mode drops to "while open" if that permission was taken away. */
    fun restore(c: Context) {
        try {
            if (mode(c) != MODE_CLOSED) return
            if (!hasBackground(c) || !register(c)) prefs(c).edit().putString("mode", MODE_OPEN).commit()
        } catch (e: Exception) { }
    }

    /** PendingIntent.FLAG_MUTABLE (Android 12+), read by name: Android adds "entering" to the intent, so it must be mutable. */
    private fun mutable(): Int = try { PendingIntent::class.java.getField("FLAG_MUTABLE").getInt(null) } catch (e: Exception) { 0 }

    private fun alertIntent(c: Context, slot: Int, extras: Intent.() -> Unit = {}): PendingIntent =
        PendingIntent.getBroadcast(c, ALERT_BASE + slot, Intent(c, ReminderReceiver::class.java).setAction(ACTION_PLACE).apply(extras),
            PendingIntent.FLAG_UPDATE_CURRENT or mutable())

    @SuppressLint("MissingPermission") // checked with hasFine just before; a SecurityException is caught
    private fun register(c: Context): Boolean {
        val lm = c.getSystemService(Context.LOCATION_SERVICE) as? LocationManager ?: return false
        if (!hasFine(c)) return false
        unregisterAll(c)
        return try {
            places(c).forEachIndexed { i, p ->
                val key = PlaceAlerts.key(p)
                val inner = alertIntent(c, i * 2) { putExtra("index", i); putExtra("outer", false); putExtra("key", key) }
                val outer = alertIntent(c, i * 2 + 1) { putExtra("index", i); putExtra("outer", true); putExtra("key", key) }
                lm.addProximityAlert(p.lat, p.lon, p.radiusM.toFloat(), -1L, inner)
                lm.addProximityAlert(p.lat, p.lon, (p.radiusM + PlaceAlerts.marginM(p.radiusM)).toFloat(), -1L, outer)
            }
            true
        } catch (e: Exception) {
            unregisterAll(c)
            false
        }
    }

    private fun unregisterAll(c: Context) {
        val lm = c.getSystemService(Context.LOCATION_SERVICE) as? LocationManager
        for (slot in 0 until PlaceAlerts.MAX_PLACES * 2) {
            try {
                val pi = alertIntent(c, slot)
                lm?.removeProximityAlert(pi)
                pi.cancel()
            } catch (e: Exception) { }
        }
    }

    /** A proximity alert from Android (the app may be closed). Never throws. */
    fun onAlert(c: Context, intent: Intent) {
        try {
            if (mode(c) != MODE_CLOSED || !intent.hasExtra(LocationManager.KEY_PROXIMITY_ENTERING)) return
            val entering = intent.getBooleanExtra(LocationManager.KEY_PROXIMITY_ENTERING, false)
            val outer = intent.getBooleanExtra("outer", false)
            val i = intent.getIntExtra("index", -1)
            val p = places(c).getOrNull(i) ?: return
            if (PlaceAlerts.key(p) != intent.getStringExtra("key")) return // the list changed since the alert was set
            val zone = when {
                !outer && entering -> PlaceZone.INSIDE
                outer && !entering -> PlaceZone.OUTSIDE
                else -> PlaceZone.EDGE
            }
            look(c, i, p, zone, System.currentTimeMillis(), firstLookSilent = false)
        } catch (e: Exception) { }
    }

    /**
     * A position fix while the app is open. Returns the names of the places just arrived at (already notified and logged).
     * A place seen for the first time only learns where you are, so opening the app at home does not remind you of home.
     */
    fun observe(c: Context, lat: Double, lon: Double, accuracyM: Double?, nowMs: Long = System.currentTimeMillis()): List<String> {
        if (mode(c) == MODE_OFF) return emptyList()
        val out = ArrayList<String>()
        places(c).forEachIndexed { i, p ->
            if (!PlaceAlerts.usableFix(accuracyM, p.radiusM)) return@forEachIndexed
            val zone = PlaceAlerts.zone(PlaceAlerts.distanceM(lat, lon, p.lat, p.lon), p.radiusM)
            if (look(c, i, p, zone, nowMs, firstLookSilent = true)) out += p.name
        }
        return out
    }

    private fun look(c: Context, i: Int, p: SavedPlace, zone: PlaceZone, nowMs: Long, firstLookSilent: Boolean): Boolean {
        val old = stateOf(c, p)
        val e = prefs(c).edit()
        if (old == null && firstLookSilent) { putState(e, p, PlaceAlerts.initial(zone)); e.commit(); return false }
        val (state, arrived) = PlaceAlerts.step(old ?: PlaceAlerts.initial(null), zone, nowMs, gapMinutes(c) * 60_000L)
        putState(e, p, state)
        if (arrived) e.putString("log", PlaceAlerts.addToLog(log(c), PlaceAlerts.logLine(ReminderEngine.local(nowMs), p.name)))
        e.commit()
        if (arrived) {
            try { ReminderEngine.notifyNow(c, NOTIFY_BASE + i, "Arrived: ${p.name}", PlaceAlerts.message(p), nowMs) } catch (ex: Exception) { }
        }
        return arrived
    }
}
