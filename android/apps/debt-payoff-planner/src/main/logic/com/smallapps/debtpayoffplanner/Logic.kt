package com.smallapps.debtpayoffplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Debt(val name: String, val balance: Double, val apr: Double, val minimum: Double)
data class PaidOff(val name: String, val month: Int, val interest: Double)
data class Result(val months: Int, val interest: Double, val order: List<PaidOff>)

/**
 * Splits at commas, except a comma between two digits, which groups thousands:
 * "Card, 1,20,000, 36, 6,000" is Card / 1,20,000 / 36 / 6,000. Num.parse refuses a badly grouped number.
 */
fun fields(line: String): List<String> = line.split(Regex("""(?<!\d),|,(?!\d)""")).map { it.trim() }

/** Lines like "Credit card, 120000, 36, 6000" (name, balance, yearly rate %, minimum payment). */
fun parseDebts(text: String?): List<Debt> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = fields(line)
        if (p.size != 4) fail("Line ${i + 1}: write name, balance, yearly rate %, minimum payment, like \"Credit card, 120000, 36, 6000\".")
        Debt(p[0].ifEmpty { "Debt ${i + 1}" }, Num.parse(p[1], "the balance on line ${i + 1}", positive = true, max = 1e11),
            Num.parse(p[2].removeSuffix("%").trim(), "the rate on line ${i + 1}", min = 0.0, max = 100.0),
            Num.parse(p[3], "the minimum payment on line ${i + 1}", positive = true, max = 1e11))
    }
    if (out.isEmpty()) fail("Add at least one debt.")
    if (out.size > 50) fail("Plan at most 50 debts at a time.")
    return out
}

const val AVALANCHE = "Avalanche (highest rate first)"
const val SNOWBALL = "Snowball (smallest balance first)"

/**
 * Each month: add a month's interest (yearly rate / 12) to every unpaid debt, pay every minimum, then put
 * whatever is left of the budget on the first unpaid debt in the chosen order. A finished debt's minimum
 * rolls into the extra payment. Results come back in the order the debts are paid off.
 */
fun payoff(debts: List<Debt>, budget: Double, method: String): Result {
    if (budget < debts.sumOf { it.minimum } - 1e-9) fail("Your monthly budget is less than the minimum payments (${Num.fmt(debts.sumOf { it.minimum })}).")
    val order = if (method == AVALANCHE) debts.indices.sortedByDescending { debts[it].apr } else debts.indices.sortedBy { debts[it].balance }
    val bal = debts.map { it.balance }.toMutableList()
    val paidMonth = IntArray(debts.size)
    val intBy = DoubleArray(debts.size)
    var month = 0
    while (bal.any { it > 0.005 }) {
        month++
        if (month > 600) fail("At this budget the debts are not paid off within 50 years. Raise the monthly budget.")
        for (i in order) if (bal[i] > 0) { val int = bal[i] * debts[i].apr / 1200; intBy[i] += int; bal[i] += int }
        var left = budget
        for (i in order) if (bal[i] > 0) { val pay = minOf(debts[i].minimum, bal[i]); bal[i] -= pay; left -= pay }
        for (i in order) if (bal[i] > 0 && left > 0) { val pay = minOf(left, bal[i]); bal[i] -= pay; left -= pay }
        for (i in order) if (bal[i] <= 0.005 && paidMonth[i] == 0) { bal[i] = 0.0; paidMonth[i] = month }
    }
    val done = debts.indices.sortedWith(compareBy({ paidMonth[it] }, { order.indexOf(it) })).map { PaidOff(debts[it].name, paidMonth[it], intBy[it]) }
    return Result(month, intBy.sum(), done)
}

fun duration(months: Int): String {
    val y = months / 12; val m = months % 12
    val parts = listOfNotNull(if (y > 0) (if (y == 1) "1 year" else "$y years") else null, if (m > 0 || y == 0) (if (m == 1) "1 month" else "$m months") else null)
    return parts.joinToString(" ")
}

fun buildSpec() = AppSpec(
    title = "Debt Payoff Planner",
    tagline = "Snowball payoff schedule",
    fields = listOf(
        Field("debts", "Debts: name, balance, yearly rate %, minimum payment", FieldType.MULTILINE, "Credit card, 120000, 36, 6000\nPersonal loan, 300000, 22, 12000\nFriend, 40000, 0, 2000"),
        Field("budget", "Total you can pay each month", default = "30000"),
        Field("method", "Method", FieldType.SELECT, SNOWBALL, listOf(SNOWBALL, AVALANCHE)),
    ),
) { v ->
    val debts = parseDebts(v["debts"])
    val budget = Num.parse(v["budget"], "the monthly budget", positive = true, max = 1e11)
    val method = if (v["method"] == AVALANCHE) AVALANCHE else SNOWBALL
    val r = payoff(debts, budget, method)
    val otherName = if (method == AVALANCHE) "snowball" else "avalanche"
    val other = payoff(debts, budget, if (method == AVALANCHE) SNOWBALL else AVALANCHE)
    val diff = Num.round(other.interest) - Num.round(r.interest) // from the shown amounts, so the figures add up on screen
    Output(
        items = listOf("Debt-free in" to duration(r.months), "Total interest" to Num.fmt(r.interest), "Total you will pay" to Num.fmt(debts.sumOf { it.balance } + r.interest),
            "Interest if you use $otherName instead" to Num.fmt(other.interest) + when {
                diff > 0.005 -> " (costs ${Num.fmt(diff)} more)"; diff < -0.005 -> " (saves ${Num.fmt(-diff)})"; else -> " (the same)" }),
        columns = listOf("Debt", "Paid off in", "Interest paid"),
        rows = r.order.map { listOf(it.name, "Month ${it.month}", Num.fmt(it.interest)) },
        note = "Snowball gives quick wins; avalanche usually costs less interest. Interest is added monthly at the yearly rate / 12; fees and rate changes are not included.",
    )
}
