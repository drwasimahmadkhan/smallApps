package com.smallapps.common

import android.content.Context
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class SpecActivityResetTest {
    class TestActivity : SpecActivity() {
        var recreations = 0
        override val spec = AppSpec("Test", "t", listOf(Field("n", "Number", default = "1"))) { v ->
            Output(items = listOf("N" to v["n"].orEmpty()))
        }
        override fun recreate() { recreations++ }
    }

    private fun findButton(v: View, label: String): Button {
        if (v is Button && v.text.toString() == label) return v
        if (v is ViewGroup) {
            for (i in 0 until v.childCount) {
                try { return findButton(v.getChildAt(i), label) } catch (_: NoSuchElementException) {}
            }
        }
        throw NoSuchElementException("No button $label")
    }

    private fun findEdit(v: View): EditText {
        if (v is EditText) return v
        if (v is ViewGroup) {
            for (i in 0 until v.childCount) {
                try { return findEdit(v.getChildAt(i)) } catch (_: NoSuchElementException) {}
            }
        }
        throw NoSuchElementException("No EditText")
    }

    @Test fun resetPersistsDefaultsAfterRecreate() {
        val app = RuntimeEnvironment.getApplication()
        val prefs = app.getSharedPreferences("values", Context.MODE_PRIVATE)
        prefs.edit().putString("n", "5").commit()

        var controller = Robolectric.buildActivity(TestActivity::class.java).setup()
        var activity = controller.get()
        assertEquals("5", findEdit(activity.window.decorView).text.toString())

        findButton(activity.window.decorView, "Reset").performClick()
        assertEquals(1, activity.recreations)
        assertNull("Reset clears saved values", prefs.getString("n", null))

        // The old instance pauses while recreate() tears it down; it must not write "5" back.
        controller.pause()
        assertNull("onPause after Reset must not re-save old values", prefs.getString("n", null))
        controller.stop().destroy()

        // The recreated Activity starts from the cleared prefs, so defaults are shown and saved.
        controller = Robolectric.buildActivity(TestActivity::class.java).setup()
        activity = controller.get()
        assertEquals("1", findEdit(activity.window.decorView).text.toString())
        controller.pause()
        assertNull("Defaults stay at default (not pinned) after recreate", prefs.getString("n", null))
        controller.stop().destroy()
    }

    @Test fun normalPauseStillSavesChangedValues() {
        val app = RuntimeEnvironment.getApplication()
        val prefs = app.getSharedPreferences("values", Context.MODE_PRIVATE)
        prefs.edit().clear().commit()

        val controller = Robolectric.buildActivity(TestActivity::class.java).setup()
        val activity = controller.get()
        findEdit(activity.window.decorView).setText("7")
        controller.pause()
        assertEquals("7", prefs.getString("n", null))
        controller.stop().destroy()
    }
}
