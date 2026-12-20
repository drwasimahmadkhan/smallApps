package com.smallapps.goldratecalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun oneTola24k() { assertEquals(350000.0, goldValue(TOLA_G, 24, 350000.0, 0.0).first, 1e-6); assertEquals(35000.0, goldValue(TOLA_G, 24, 350000.0, 10.0).second, 1e-6) }
    @Test fun karat22() { assertEquals(350000.0 * 22 / 24, goldValue(TOLA_G, 22, 350000.0, 0.0).first, 1e-6); assertEquals(175000.0, goldValue(TOLA_G, 12, 350000.0, 0.0).first, 1e-6) }
    @Test fun units() { assertEquals(TOLA_G * 2, toGrams(1.0, 6.0, 48.0, 0.0), 1e-9); assertEquals(TOLA_G / 12, toGrams(0.0, 0.0, 8.0, 0.0), 1e-9) }
    @Test fun screen() {
        // 1 tola 22K at 350,000 = 320,833.33; selling with a 5% cut = 304,791.67; with 10% making 352,916.67; 24K per 10 g = 350,000 / 11.6638 x 10.
        val o = spec.compute(spec.defaults() + mapOf("cut" to "5", "making" to "10"))
        assertEquals("320,833.33", o.items[0].second); assertEquals("304,791.67", o.items[1].second); assertEquals("352,916.67", o.items[2].second)
        assertEquals("10.692 g (91.7%)", o.items[4].second); assertEquals("300,073.63", o.items[5].second); assertEquals("22K rate per tola" to "320,833.33", o.items[6])
    }
    @Test fun mixedUnits21k() {
        // 2 tola 6 masha = 2.5 tola = 29.160 g, plus 5 g = 34.160 g. 21K is 87.5% pure: 29.890 g = 2.5626 tola x 350,000 = 896,907.22.
        val o = spec.compute(spec.defaults() + mapOf("tola" to "2", "masha" to "6", "grams" to "5", "karat" to "21"))
        assertEquals("896,907.22", o.items[0].second); assertEquals("34.160 g (2.929 tola)", o.items[3].second); assertEquals("29.890 g (87.5%)", o.items[4].second)
        // Blank weight boxes count as 0.
        assertEquals("350,000.00", spec.compute(spec.defaults() + mapOf("karat" to "24", "masha" to "", "ratti" to "")).items[0].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("tola" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("rate" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("cut" to "120")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("tola" to "-1")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("rate" to "3,50,00")) }
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + mapOf("tola" to "", "masha" to "0")) }
        assertEquals("Enter the weight of the gold.", e.message)
    }
}
