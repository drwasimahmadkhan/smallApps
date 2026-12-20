package com.smallapps.debtpayoffplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Debt(val name: String, val balance: Double, val apr: Double, val minimum: Double)
data class Result(val months: Int, val interest: Double, val order: List<Pair<String, Int>>)

/** Lines like "Credit card, 120000, 36, 6000" (name, balance, yearly rate %, minimum payment). */
fun parseDebts(text: String?): List<Debt> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 4) fail("Line ${i + 1}: write name, balance, yearly rate %, minimum payment.")
        Debt(p[0].ifEmpty { "Debt ${i + 1}" }, Num.parse(p[1], "Balance on line ${i + 1}", positive = true, max = 1e11),
            Num.parse(p[2], "Rate on line ${i + 1}", min = 0.0, max = 100.0), Num.parse(p[3], "Minimum on line ${i + 1}", positive = true))
    }
    if (out.isEmpty()) fail("Add at least one debt.")
    return out
}

/** Pay minimums on all, put everything extra on the first unpaid debt in the chosen order. */
fun payoff(debts: List<Debt>, budget: Double, method: String): Result {
    val order = if (method == "Avalanche (highest rate first)") debts.sortedByDescending { it.apr } else debts.sortedBy { it.balance }
    val bal = order.map { it.balance }.toMutableList()
    val done = mutableListOf<Pair<String, Int>>()
    val finished = BooleanArray(order.size)
    var interest = 0.0
    var month = 0
    if (budget < debts.sumOf { it.minimum }) fail("Your monthly budget is less than the minimum payments (${Num.fmt(debts.sumOf { it.minimum })}).")
    while (bal.any { it > 0.005 }) {
        month++
        if (month > 600) fail("At this budget the debts are not paid off within 50 years. Raise the monthly budget.")
        for (i in order.indices) if (bal[i] > 0) { val int = bal[i] * order[i].apr / 1200; interest += int; bal[i] += int }
        var left = budget
        for (i in order.indices) if (bal[i] > 0) { val pay = minOf(order[i].minimum, bal[i]); bal[i] -= pay; left -= pay }
        for (i in order.indices) if (bal[i] > 0 && left > 0) { val pay = minOf(left, bal[i]); bal[i] -= pay; left -= pay }
        for (i in order.indices) if (bal[i] <= 0.005 && !finished[i]) { bal[i] = 0.0; finished[i] = true; done += order[i].name to month }
    }
    return Result(month, interest, done)
}

fun buildSpec() = AppSpec(
    title = "Debt Payoff Planner",
    tagline = "Snowball payoff schedule",
    fields = listOf(
        Field("debts", "Debts: name, balance, yearly rate %, minimum payment", FieldType.MULTILINE, "Credit card, 120000, 36, 6000\nPersonal loan, 300000, 22, 12000\nFriend, 40000, 0, 2000"),
        Field("budget", "Total you can pay each month", default = "30000"),
        Field("method", "Method", FieldType.SELECT, "Snowball (smallest balance first)", listOf("Snowball (smallest balance first)", "Avalanche (highest rate first)")),
    ),
) { v ->
    val debts = parseDebts(v["debts"])
    val budget = Num.parse(v["budget"], "Monthly budget", positive = true, max = 1e11)
    val r = payoff(debts, budget, v["method"] ?: "")
    val other = payoff(debts, budget, if (v["method"]?.startsWith("Avalanche") == true) "Snowball" else "Avalanche (highest rate first)")
    Output(
        items = listOf("Debt-free in" to "${r.months / 12} years ${r.months % 12} months", "Total interest" to Num.fmt(r.interest), "Total you will pay" to Num.fmt(debts.sumOf { it.balance } + r.interest), "Other method's interest" to Num.fmt(other.interest)),
        columns = listOf("Paid off", "Month"), rows = r.order.map { listOf(it.first, "${it.second}") },
        note = "Snowball gives quick wins; avalanche usually costs less interest. Interest is worked out monthly.",
    )
}
