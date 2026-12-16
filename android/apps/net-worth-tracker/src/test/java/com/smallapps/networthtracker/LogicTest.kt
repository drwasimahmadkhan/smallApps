package com.smallapps.networthtracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("2,765,000", o.items[0].second); assertEquals("3,560,000", o.items[1].second); assertEquals("795,000", o.items[2].second)
        assertEquals("22.3%", o.items[3].second); assertEquals("+265,000 (10.6%)", o.items[4].second)
        assertEquals(listOf("Car", "Asset", "1,800,000", "51%"), o.rows[0]); assertEquals("Gold (5 tola)", o.rows[1][0])
    }
    @Test fun commaInName() = assertEquals("Plot, phase 2" to 5.0, items("Plot, phase 2, 5", "Asset")[0])
    @Test fun noPrev() = assertEquals(4, buildSpec().compute(buildSpec().defaults() + ("previous" to "")).items.size)
}
