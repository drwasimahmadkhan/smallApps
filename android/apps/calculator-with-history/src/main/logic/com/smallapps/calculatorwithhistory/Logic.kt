package com.smallapps.calculatorwithhistory

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.pow
import kotlin.math.sqrt

const val LIMIT = 1e15

/**
 * Evaluates one line: + - × ÷ (also * x /), ^ for powers, brackets, √ or sqrt, and %.
 * Like a pocket calculator, "a + b%" adds b percent of a (2,000 + 10% = 2,200); elsewhere b% is b ÷ 100.
 * [ans] is the previous answer and [mem] the memory value M.
 */
class Calc(private val s: String, private val ans: Double?, private val mem: Double, private val shown: String = s) {
    private var i = 0
    private data class V(val v: Double, val pct: Boolean = false)

    fun run(): Double {
        val r = expr().v
        skip()
        if (i < s.length) fail("I don't understand \"${s.substring(i)}\" in \"$shown\".")
        return check(r)
    }

    private fun check(x: Double): Double {
        if (x.isNaN()) fail("\"$shown\" has no real answer.")
        if (x.isInfinite() || abs(x) > LIMIT) fail("\"$shown\" is too big for this calculator (more than a thousand trillion).")
        return x
    }

    private fun skip() { while (i < s.length && s[i] == ' ') i++ }
    private fun peek(): Char? { skip(); return s.getOrNull(i) }

    private fun expr(): V {
        var a = term()
        while (true) {
            val c = peek() ?: break
            if (c != '+' && c != '-' && c != '−') break
            i++
            val b = term()
            val bv = if (b.pct) a.v * b.v else b.v // "a + 10%" means 10% of a
            a = V(check(if (c == '+') a.v + bv else a.v - bv))
        }
        return a
    }

    private fun term(): V {
        var a = unary()
        while (true) {
            val c = peek() ?: break
            if (c !in "*×x/÷") break
            i++
            val b = unary()
            a = if (c == '/' || c == '÷') { if (b.v == 0.0) fail("Can't divide by zero in \"$shown\"."); V(check(a.v / b.v)) } else V(check(a.v * b.v))
        }
        return a
    }

    private fun unary(): V {
        val c = peek()
        if (c == '-' || c == '−') { i++; val u = unary(); return V(-u.v, u.pct) }
        if (c == '+') { i++; return unary() }
        return power()
    }

    private fun power(): V {
        val base = postfix()
        if (peek() == '^') {
            i++
            val e = unary()
            if (base.v == 0.0 && e.v < 0) fail("Can't divide by zero in \"$shown\".")
            return V(check(base.v.pow(e.v)))
        }
        return base
    }

    private fun postfix(): V {
        val p = primary()
        if (peek() == '%') { i++; return V(p / 100, true) }
        return V(p)
    }

    private fun primary(): Double {
        val c = peek() ?: fail("\"$shown\" ends too soon.")
        if (c == '(') {
            i++; val v = expr().v
            if (peek() != ')') fail("A bracket is not closed in \"$shown\".")
            i++; return v
        }
        if (c == '√' || s.startsWith("sqrt", i, ignoreCase = true)) {
            i += if (c == '√') 1 else 4
            val v = primary()
            if (v < 0) fail("\"$shown\" asks for the square root of a negative number.")
            return sqrt(v)
        }
        if (s.startsWith("ans", i, ignoreCase = true)) { i += 3; return ans ?: fail("There is no earlier answer for \"ans\" in \"$shown\".") }
        if (c == 'M' || c == 'm') { i++; return mem }
        val m = Regex("""\d[\d,]*(\.\d+)?|\.\d+""").find(s, i)?.takeIf { it.range.first == i } ?: fail("I don't understand \"${s.substring(i)}\" in \"$shown\".")
        i = m.range.last + 1
        return Num.parse(m.value, "the number ${m.value}", max = LIMIT)
    }
}

data class Step(val entry: String, val result: Double, val note: String, val fresh: Boolean)

/**
 * Each line is a sum. A line that starts with an operator (+ 200, × 3, - 10%) carries on from the answer above;
 * any other line starts a new calculation. Text after # is a note. "=" lines are ignored.
 */
fun runTape(text: String?, mem: Double): List<Step> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() && it != "=" }
    if (lines.isEmpty()) fail("Type a sum, like \"1250 + 340\".")
    if (lines.size > 200) fail("Keep the tape to 200 lines or fewer.")
    var last: Double? = null
    return lines.mapIndexed { n, raw ->
        val note = raw.substringAfter("#", "").trim()
        val e = raw.substringBefore("#").trim().removeSuffix("=").trim()
        if (e.isEmpty()) fail("Line ${n + 1} has a note but no sum.")
        if (e.length > 200) fail("Line ${n + 1} is too long.")
        val carry = e[0] in "+-−*×x/÷^"
        if (carry && last == null) fail("Line ${n + 1} starts with \"${e[0]}\" but there is no answer above it to carry on from.")
        val r = Calc(if (carry) "ans $e" else e, last, mem, e).run()
        last = r
        Step(e, r, note, !carry)
    }
}

/** Grand total (GT): the final answer of each separate calculation, added up. */
fun grandTotal(steps: List<Step>): Double = steps.indices.filter { it == steps.size - 1 || steps[it + 1].fresh }.sumOf { steps[it].result }

fun buildSpec() = AppSpec(
    title = "Calculator with History",
    tagline = "Calculator that keeps the tape",
    fields = listOf(
        Field("tape", "Tape: one sum per line (start a line with + - × ÷ to carry on)", FieldType.MULTILINE,
            "1250 + 340 # groceries\n× 3\n- 500 # advance paid\n12500 / 4 # bill split 4 ways\n+ 17% # with sales tax\n45 × 120 # bags × price\n- 10% # discount\nM × 3",
            help = "Use ^ for powers, √ for square root, ( ) for brackets, M for the memory value and ans for the answer above. Text after # is a note. To start a new sum with a minus number, use brackets: (-5) + 3."),
        Field("mem", "Memory value M", default = "280"),
        Field("decimals", "Decimal places to show", default = "2"),
        Field("commas", "Show thousands separators", FieldType.CHECK, "true"),
    ),
) { v ->
    val mem = Num.parse(v["mem"], "Memory value", min = -LIMIT, max = LIMIT)
    val dec = Num.parseInt(v["decimals"], "Decimal places", min = 0, max = 10)
    val steps = runTape(v["tape"], mem)
    fun f(x: Double): String {
        // With 0 decimals Num.fmt is used: Num.fmtSmart(n, 0) drops real zeros from whole numbers of 1e15 and more ("1,000,000,000,000,").
        val r = Num.round(x, dec)
        val s = (if (dec == 0) Num.fmt(r, 0) else Num.fmtSmart(r, dec)).let { if (it == "-0") "0" else it }
        return if (v["commas"] == "false") s.replace(",", "") else s
    }
    val chains = steps.count { it.fresh }
    Output(
        items = listOf(
            "Answer" to f(steps.last().result),
            "Grand total (GT)" to f(grandTotal(steps)),
            "Calculations" to "$chains, in ${steps.size} lines",
            "Biggest answer" to f(steps.maxOf { it.result }),
            "Memory (M)" to f(mem),
        ),
        text = steps.joinToString("\n") { "${it.entry} = ${f(it.result)}" + if (it.note.isNotEmpty()) "   (${it.note})" else "" },
        columns = listOf("#", "Entry", "Answer", "Note"),
        rows = steps.mapIndexed { n, s -> listOf("${n + 1}", s.entry, f(s.result), s.note) },
        note = "The grand total adds the last answer of each separate calculation, like the GT key on a shop calculator.",
    )
}
