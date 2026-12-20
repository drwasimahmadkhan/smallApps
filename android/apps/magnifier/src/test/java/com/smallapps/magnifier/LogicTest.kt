package com.smallapps.magnifier

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val d = buildSpec().defaults()
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)

    @Test fun defaultsWorkedByHand() {
        // 12 cm, 50 degrees: the camera sees 2 x 120 x tan 25 = 2 x 120 x 0.466308 = 111.91 mm of page at 1x, 55.96 mm at 2x.
        // On a 62 mm picture that is 62 / 55.96 = 1.108x; 7 pt looks like 7.76 pt = 2.74 mm letters.
        val o = run()
        assertEquals("1.1×", o.items[0].second)
        assertEquals("8 pt (2.7 mm letters)", o.items[1].second)
        assertEquals("5.6 cm", o.items[2].second)
        // Zoom for 14 pt: 14 / 7 x 111.91 / 62 = 3.61x. At 2x: 62 x 2 x 7 / (14 x 0.932616) = 66.5 mm, nearer than 10 cm focus.
        assertEquals("3.6×", o.items[3].second)
        assertEquals("6.6 cm, closer than the camera can focus (10 cm): use more zoom instead", o.items[4].second)
        // Table row for 4x: 62 / 27.98 = 2.216x, 7 x 2.216 = 15.5 pt, 2.8 cm of page.
        assertEquals(listOf("4×", "2.2×", "16 pt", "2.8 cm"), o.rows[3])
    }

    @Test fun formulasAgainstHandValues() {
        // 10 cm, 60 degrees, 4x: 2 x 100 x tan 30 / 4 = 2 x 100 x 0.577350 / 4 = 28.8675 mm; 65 mm screen -> 2.2517x.
        assertEquals(28.8675, pageWidthSeen(100.0, 60.0, 4.0), 1e-3)
        assertEquals(2.2517, magnification(100.0, 60.0, 4.0, 65.0), 1e-3)
        // 1080 pixels at 420 dpi = 2.5714 inches = 65.31 mm.
        assertEquals(65.31, screenMm(1080, 420f), 0.01)
        val ratios = listOf(100, 102, 104, 108, 150, 200, 250, 300, 400)
        assertEquals(4, nextZoom(ratios, 0, up = true))   // 102, 104 and 108 are less than 25% more than 100
        assertEquals(5, nextZoom(ratios, 4, up = true))   // 150 x 1.25 = 187.5 -> 200
        assertEquals(3, nextZoom(ratios, 4, up = false))  // 108 x 1.25 = 135 <= 150
        assertEquals(8, nextZoom(ratios, 8, up = true)); assertEquals(0, nextZoom(ratios, 0, up = false))
    }

    @Test fun easyCasesAndWarnings() {
        // Large print needs no zoom: 14 pt wanted from 12 pt at 5 cm, 1x: 62 / (2 x 50 x 0.466308) = 1.33x already.
        val o = run(mapOf("text" to "12", "distance" to "5", "zoom" to "1"))
        assertEquals("No zoom needed: at 1× it already looks like 16 pt", o.items[3].second)
        assertTrue(o.note.startsWith("At 5 cm the camera may not focus (closest 10 cm)"))
        assertEquals("1.3×", o.items[0].second)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("zoom" to "0.5")) }
        assertEquals("The camera zoom must be at least 1.", e.message)
        assertThrows(InputError::class.java) { run(mapOf("distance" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("angle" to "180")) }
        assertThrows(InputError::class.java) { run(mapOf("text" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("screen" to "1e9")) }
        assertThrows(InputError::class.java) { screenMm(0, 400f) }
    }
}
