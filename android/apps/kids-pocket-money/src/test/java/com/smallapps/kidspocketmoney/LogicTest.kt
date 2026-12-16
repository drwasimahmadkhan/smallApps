package com.smallapps.kidspocketmoney

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() { val o = buildSpec().compute(buildSpec().defaults()); assertEquals("150.00", o.items[0].second); assertEquals("32 weeks", o.items[2].second); assertEquals("7,800.00", o.items[3].second) }
    @Test fun reached() { assertEquals("Already there", buildSpec().compute(buildSpec().defaults() + ("have" to "7000")).items[2].second) }
    @Test fun noSaving() { assertEquals("Save a little to get there", buildSpec().compute(buildSpec().defaults() + ("save" to "0")).items[2].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("save" to "120")) } }
}
