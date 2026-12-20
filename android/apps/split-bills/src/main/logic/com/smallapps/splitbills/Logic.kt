package com.smallapps.splitbills

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Expense(val payer: String, val amount: Double, val among: List<String>)

/**
 * Lines like "Ali paid 3000 for dinner", "Ali paid Rs 3,000" or "Sara paid 1200 for taxi: Sara, Ali". No list after ":"
 * means everyone. Line numbers in messages are the lines as typed, blank lines included.
 */
fun parseExpenses(text: String?, people: List<String>): List<Expense> {
    val re = Regex("""^\s*(.+?)\s+paid\s+(?:rs\.?\s*)?([\d,.]+)(?:\s*rupees)?(?:\s+for\s+[^:]*)?(?::\s*(.+))?$""", RegexOption.IGNORE_CASE)
    val out = text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, line) ->
        val m = re.matchEntire(line) ?: fail("Line ${i + 1}: write it like \"Ali paid 3000 for dinner\".")
        val payer = find(people, m.groupValues[1], i)
        val among = m.groupValues[3].takeIf { it.isNotBlank() }?.split(",")?.map { find(people, it, i) }?.distinct() ?: people
        Expense(payer, Num.parse(m.groupValues[2], "Amount on line ${i + 1}", positive = true, max = 1e10), among)
    }
    if (out.isEmpty()) fail("Add at least one expense.")
    return out
}

private fun find(people: List<String>, name: String, i: Int) =
    people.firstOrNull { it.equals(name.trim(), ignoreCase = true) } ?: fail("Line ${i + 1}: \"${name.trim()}\" is not in the people list.")

/** Net balance per person, then the fewest simple transfers (largest debtor pays largest creditor). */
fun settle(people: List<String>, exp: List<Expense>): Pair<Map<String, Double>, List<Triple<String, String, Double>>> {
    val net = people.associateWith { 0.0 }.toMutableMap()
    for (e in exp) { net[e.payer] = net[e.payer]!! + e.amount; e.among.forEach { net[it] = net[it]!! - e.amount / e.among.size } }
    val cred = net.filter { it.value > 0.005 }.map { it.key to it.value }.sortedByDescending { it.second }.toMutableList()
    val debt = net.filter { it.value < -0.005 }.map { it.key to -it.value }.sortedByDescending { it.second }.toMutableList()
    val moves = mutableListOf<Triple<String, String, Double>>()
    while (cred.isNotEmpty() && debt.isNotEmpty()) {
        val (c, ca) = cred[0]; val (d, da) = debt[0]; val x = minOf(ca, da)
        moves += Triple(d, c, x)
        if (ca - x > 0.005) cred[0] = c to ca - x else cred.removeAt(0)
        if (da - x > 0.005) debt[0] = d to da - x else debt.removeAt(0)
        cred.sortByDescending { it.second }; debt.sortByDescending { it.second }
    }
    return net to moves
}

fun buildSpec() = AppSpec(
    title = "Split Bills",
    tagline = "Split expenses among friends",
    fields = listOf(
        Field("people", "People (comma separated)", FieldType.TEXT, "Ali, Sara, Usman"),
        Field("exp", "Expenses, one per line", FieldType.MULTILINE, "Ali paid 3000 for dinner\nSara paid 1200 for taxi\nUsman paid 600 for ice cream: Usman, Sara",
            help = "After a colon, list who shared it. Otherwise it is split among everyone."),
    ),
) { v ->
    val people = v["people"].orEmpty().split(",").map { it.trim() }.filter { it.isNotEmpty() }.distinctBy { it.lowercase() }
    if (people.size < 2) fail("Add at least two people.")
    val exp = parseExpenses(v["exp"], people)
    val (net, moves) = settle(people, exp)
    Output(
        items = listOf("Total spent" to Num.fmt(exp.sumOf { it.amount }), "Transfers needed" to "${moves.size}",
            "Biggest payer" to exp.groupBy { it.payer }.mapValues { (_, l) -> l.sumOf { it.amount } }.maxBy { it.value }.let { "${it.key} (${Num.fmt(it.value)})" }),
        columns = listOf("Who pays", "To", "Amount"), rows = moves.map { listOf(it.first, it.second, Num.fmt(it.third)) },
        text = people.joinToString("\n") { p -> val n = net[p]!!; "$p: " + when { n >= 0.005 -> "gets back ${Num.fmt(n)}"; n <= -0.005 -> "owes ${Num.fmt(-n)}"; else -> "settled" } },
    )
}
