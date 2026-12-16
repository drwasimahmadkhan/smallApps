package com.smallapps.randomnumberanddice

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.random.Random

fun roll(mode: String, count: Int, lo: Long, hi: Long, unique: Boolean, rnd: Random): List<String> = when (mode) {
    "Dice (1-6)" -> List(count) { "${rnd.nextInt(1, 7)}" }
    "Coin" -> List(count) { if (rnd.nextBoolean()) "Heads" else "Tails" }
    else -> {
        if (lo > hi) fail("The lowest number must not be more than the highest.")
        val span = hi - lo + 1
        if (unique && count > span) fail("There are only $span different numbers in that range.")
        if (unique) {
            val seen = LinkedHashSet<Long>()
            while (seen.size < count) seen += rnd.nextLong(lo, hi + 1)
            seen.map { "$it" }
        } else List(count) { "${rnd.nextLong(lo, hi + 1)}" }
    }
}

fun buildSpec(rnd: Random = Random.Default) = AppSpec(
    title = "Random Number & Dice",
    tagline = "Dice, coin and numbers",
    fields = listOf(
        Field("mode", "What", FieldType.SELECT, "Dice (1-6)", listOf("Dice (1-6)", "Coin", "Number in a range")),
        Field("count", "How many", default = "2"),
        Field("lo", "Lowest number", default = "1"),
        Field("hi", "Highest number", default = "100"),
        Field("unique", "No repeats (numbers)", FieldType.CHECK, "true"),
    ),
) { v ->
    val mode = v["mode"] ?: "Dice (1-6)"
    val count = Num.parseInt(v["count"], "How many", min = 1, max = 100)
    val lo = Num.parse(v["lo"], "Lowest", min = -1e15, max = 1e15); val hi = Num.parse(v["hi"], "Highest", min = -1e15, max = 1e15)
    if (lo != Math.floor(lo) || hi != Math.floor(hi)) fail("Use whole numbers for the range.")
    val r = roll(mode, count, lo.toLong(), hi.toLong(), v["unique"] == "true", rnd)
    val items = mutableListOf("Result" to r.joinToString("  "))
    if (mode == "Dice (1-6)" && count > 1) items += "Total" to "${r.sumOf { it.toInt() }}"
    if (mode == "Coin" && count > 1) items += "Heads" to "${r.count { it == "Heads" }} of $count"
    if (mode == "Number in a range" && count > 1) items += "Sorted" to r.map { it.toLong() }.sorted().joinToString("  ")
    Output(items = items, note = "Press the button again to roll again.")
}
