package com.smallapps.firstaidguideoffline

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail

val AGES = listOf("Adult", "Child (1 year to puberty)", "Baby (under 1 year)")

/** One emergency. [steps] may depend on the age group (index into [AGES]); "#" is replaced by the emergency number. */
class Topic(val name: String, val keywords: String, val steps: (Int) -> List<String>, val dont: List<String>, val help: String)

private fun same(vararg s: String): (Int) -> List<String> = { s.toList() }

/*
 * Content follows widely published lay first-aid guidance: the IFRC International First Aid, Resuscitation and Education
 * Guidelines 2020, the American Heart Association and Resuscitation Council UK basic life support guidance (CPR and choking),
 * and WHO guidance on snakebite, animal bites (rabies) and oral rehydration.
 */
val TOPICS = listOf(
    Topic("Not breathing (CPR)", "cpr unconscious collapse cardiac arrest heart stopped resuscitation", { age ->
        val start = listOf(
            "Check it is safe, then tap their shoulders and shout. If they do not respond and are not breathing normally (or only gasping), it is cardiac arrest.",
            "Call # now and put the phone on speaker. Send someone to fetch an AED (defibrillator) if there is one nearby.")
        start + when (age) {
            0 -> listOf(
                "Kneel beside them. Put the heel of one hand in the centre of the chest, the other hand on top, arms straight.",
                "Push hard and fast: 5 to 6 cm deep, 100 to 120 times a minute, letting the chest come fully back up each time.",
                "If you are trained and willing, give 2 rescue breaths after every 30 pushes. If not, keep doing pushes only, without stopping.")
            1 -> listOf(
                "If you are alone with no phone, do CPR for 2 minutes first, then go and call #.",
                "Push on the centre of the chest with one or two hands, about 5 cm deep (one third of the chest), 100 to 120 times a minute.",
                "After every 30 pushes, tilt the head back, lift the chin, pinch the nose and give 2 breaths, each just enough to make the chest rise.")
            else -> listOf(
                "If you are alone with no phone, do CPR for 2 minutes first, then take the baby with you to call #.",
                "Lay the baby on a firm surface. Push with two fingers just below the line between the nipples, about 4 cm deep (one third of the chest), 100 to 120 times a minute.",
                "After every 30 pushes, keep the head level, cover the baby's mouth and nose with your mouth and give 2 gentle breaths.")
        } + listOf(
            "When an AED arrives, switch it on and do exactly what it says.",
            "Do not stop until help takes over, they start breathing normally, or you are too exhausted to go on.")
    }, listOf("Do not stop pushes to check for a pulse.", "Do not leave them alone unless you must go to call for help."),
        "Always call # for anyone who is unresponsive and not breathing normally."),
    Topic("Choking", "choke choking food stuck throat cannot breathe cough", { age ->
        if (age == 2) listOf(
            "If the baby cannot cry, cough or breathe, lay them face down along your forearm with the head lower than the chest, supporting the jaw.",
            "Give up to 5 firm back blows between the shoulder blades with the heel of your hand.",
            "If it is still stuck, turn the baby face up along your arm and give up to 5 chest thrusts: two fingers in the centre of the chest, just below the nipple line, pushing down sharply.",
            "Keep repeating 5 back blows and 5 chest thrusts. Call # if the object has not come out after three rounds.",
            "If the baby becomes unresponsive, call # and start CPR (Not breathing, Baby).")
        else listOf(
            "Ask \"Are you choking?\" If they can cough, tell them to keep coughing and stay with them.",
            "If they cannot cough, speak or breathe, lean them forward and give up to 5 sharp back blows between the shoulder blades with the heel of your hand.",
            "If it is still stuck, give up to 5 abdominal thrusts: stand behind them, put a fist just above the navel, hold it with your other hand and pull sharply inwards and upwards.",
            "Keep repeating 5 back blows and 5 abdominal thrusts. Call # if the object has not come out after three rounds.",
            "If they become unresponsive, call # and start CPR.")
    }, listOf("Never give abdominal thrusts to a baby under 1 year.", "Do not poke your fingers blindly into the mouth: you can push the object further in."),
        "Anyone given abdominal or chest thrusts should be checked by a doctor afterwards, even if they seem fine."),
    Topic("Severe bleeding", "bleeding blood cut wound knife accident haemorrhage", same(
        "Protect your hands with gloves or a clean plastic bag if you can.",
        "Press firmly on the wound with a clean cloth or pad, and keep pressing for at least 10 minutes without lifting it to look.",
        "If blood soaks through, put more cloth on top and keep pressing. Do not take the first pad off.",
        "Call # for heavy bleeding. Help them lie down and keep them warm.",
        "If something is stuck in the wound, leave it in and press on both sides of it, not on it.",
        "If bleeding from an arm or leg will not stop with firm pressure and you are trained, use a tourniquet above the wound and note the time."),
        listOf("Do not pull out an object stuck in the wound.", "Do not keep lifting the pad to check."),
        "Call # if the bleeding is heavy, spurting, or will not stop after 10 minutes of firm pressure."),
    Topic("Burns and scalds", "burn burns scald hot water fire oil steam chemical", same(
        "Cool the burn under cool or lukewarm running water for 20 minutes, as soon as possible.",
        "Take off rings, watches and clothing near the burn, unless they are stuck to the skin.",
        "Cover the burn loosely with cling film or a clean plastic bag (lay it on, do not wrap tightly).",
        "Keep the person warm: cool the burn, not the whole body, especially a child.",
        "For a chemical burn, brush off any powder and rinse with running water for at least 20 minutes."),
        listOf("Do not put ice, butter, toothpaste, oil or any cream on the burn.", "Do not burst blisters or peel off skin."),
        "Get medical help for any burn on a child or baby, burns bigger than the person's palm, burns on the face, hands, feet or private parts, and all electrical and chemical burns."),
    Topic("Heatstroke", "heat stroke heatstroke sun hot summer loo temperature exhaustion", same(
        "Move them to a cool, shaded place out of the sun.",
        "Call # if they are confused, not sweating, have a fit or are not fully awake: heatstroke is an emergency.",
        "Take off extra clothing.",
        "Cool them fast: wet the skin with cool water and fan them; put cold wet cloths or cold packs on the neck, armpits and groin.",
        "If they are fully awake and can swallow, give sips of cool water or ORS.",
        "Keep cooling them until help arrives or they feel normal again."),
        listOf("Do not give drinks to someone who is drowsy or confused.", "Do not leave them alone."),
        "Call # for confusion, a fit, unconsciousness or a very high temperature. Mild heat exhaustion should improve within 30 minutes of cooling and fluids; if not, get help."),
    Topic("Fainting", "faint fainted fainting dizzy passed out collapse", same(
        "Lay them down on their back.",
        "Raise their legs (on a chair or cushions) to help blood get back to the brain.",
        "Loosen tight clothing and give them fresh air; keep people from crowding round.",
        "They should come round within a minute or two. Help them sit up slowly when they do.",
        "If they do not come round within a minute or two, call # and check their breathing; if they are not breathing normally, start CPR."),
        listOf("Do not sit them up quickly.", "Do not give food or drink until they are fully awake."),
        "Get medical advice if they hit their head, are pregnant, have chest pain, or faint without any clear reason."),
    Topic("Seizure (fit)", "seizure fit fits epilepsy convulsion jerking mirgi", same(
        "Stay calm and note the time the fit started.",
        "Move hard or sharp things away and put something soft under their head.",
        "When the jerking stops, turn them onto their side (recovery position) and check they are breathing.",
        "Stay with them and talk calmly until they are fully awake."),
        listOf("Do not hold them down.", "Do not put anything in their mouth, not even a spoon or your fingers.", "Do not give food or drink until fully awake."),
        "Call # if the fit lasts more than 5 minutes, another fit follows, it is their first fit, they are injured or pregnant, or they do not wake up."),
    Topic("Snake bite", "snake bite snakebite cobra viper venom saanp", same(
        "Move away from the snake. Do not try to catch or kill it.",
        "Keep the person calm and still, lying down: moving spreads the venom.",
        "Take off rings, bangles, watches and tight clothing near the bite before it swells.",
        "Keep the bitten arm or leg still, like a broken bone, with a splint or sling.",
        "Call # or take them straight to a hospital that has anti-snake venom. Carry them if you can rather than letting them walk."),
        listOf("Do not cut the wound or suck out the venom.", "Do not tie a tight band or tourniquet.", "Do not put ice, herbs or any medicine on it.", "Do not wait for symptoms before going to hospital."),
        "Every snake bite needs a hospital check, even if the snake looked harmless."),
    Topic("Dog or animal bite", "dog bite animal bite cat monkey bat rabies scratch", same(
        "Wash the wound straight away with soap and plenty of running water for 15 minutes.",
        "Then apply an antiseptic such as povidone-iodine if you have it.",
        "Cover loosely with a clean dressing.",
        "Go to a hospital the same day for the rabies vaccine. Bites or scratches that break the skin, or saliva on a wound, eyes or mouth, also need rabies immunoglobulin.",
        "Ask whether you need a tetanus injection."),
        listOf("Do not put chilli, mud, oil or any home remedy on the wound.", "Do not wait to see if the animal gets sick before starting vaccines."),
        "Rabies is almost always fatal once symptoms start, but vaccines given in time prevent it: never skip the hospital visit for a dog bite."),
    Topic("Broken bone", "fracture broken bone arm leg wrist sprain fall", same(
        "Keep the injured part still and support it in the position you found it, padding with rolled clothes.",
        "Do not try to straighten it.",
        "For an arm, a sling made from a scarf or dupatta helps. For a leg, keep them lying still.",
        "If bone shows through the skin, cover it with a clean cloth and press around it, not on it.",
        "Hold a cold pack wrapped in cloth on the swelling for up to 20 minutes.",
        "Take them to hospital. Call # for a suspected break of the neck, back, hip or thigh, and do not move them unless they are in danger."),
        listOf("Do not move someone who may have a neck or back injury.", "Do not give food or drink in case they need an operation."),
        "Call # if the limb is cold, pale or numb below the injury, or for any neck, back, hip or thigh injury."),
    Topic("Nosebleed", "nose bleed nosebleed nakseer", same(
        "Sit down and lean forward (not back).",
        "Pinch the soft part of the nose, just below the bony bridge, for 10 to 15 minutes without letting go.",
        "Breathe through the mouth and spit out any blood.",
        "A cold cloth on the bridge of the nose can help."),
        listOf("Do not tilt the head back: blood runs down the throat.", "Do not keep releasing to check."),
        "Get medical help if bleeding lasts more than 20 minutes, follows a head injury, is very heavy, or happens with blood-thinning medicine."),
    Topic("Swallowed poison", "poison poisoning swallowed medicine overdose chemical kerosene bleach pesticide", same(
        "Find out what was swallowed, how much and when. Keep the bottle or packet.",
        "Call # or go to the nearest hospital emergency straight away, taking the container with you.",
        "If they are unconscious but breathing, put them in the recovery position (on their side).",
        "If they are not breathing normally, start CPR, wiping the mouth first."),
        listOf("Do not make them vomit.", "Do not give milk, salt water or anything else to eat or drink unless a doctor says so."),
        "Get help for any swallowed medicine overdose, chemical, kerosene or pesticide, even if they seem well at first."),
    Topic("Electric shock", "electric shock current electrocution wire electricity", same(
        "Do not touch them while they are still touching the electricity.",
        "Switch off the mains or pull out the plug. If you cannot, stand on something dry (wood, rubber or paper) and push the source away with a dry wooden stick.",
        "For high-voltage lines, keep well away and call # and the power company.",
        "Once it is safe, check their breathing. If they are not breathing normally, start CPR.",
        "Cool any burns with running water for 20 minutes."),
        listOf("Do not use anything metal or wet to move the wire."),
        "Everyone who has had an electric shock should see a doctor, even if they seem fine."),
    Topic("Diarrhoea and dehydration", "diarrhoea diarrhea loose motions dehydration vomiting ors cholera", same(
        "Give ORS (oral rehydration salts) after every loose stool: small sips often. Mix one packet with the amount of clean water printed on it.",
        "No packet? WHO's home mix: 6 level teaspoons of sugar and half a level teaspoon of salt in 1 litre of clean, boiled and cooled water.",
        "Keep breastfeeding babies, and keep giving normal food.",
        "For children, a health worker may give zinc tablets for 10 to 14 days."),
        listOf("Do not give fizzy drinks or packaged juices instead of ORS.", "Do not stop feeding."),
        "Get help quickly for blood in the stool, a very sleepy or floppy child, sunken eyes, not drinking, passing very little urine, vomiting everything, or a high fever."),
    Topic("Heart attack", "heart attack chest pain angina", same(
        "Call # straight away.",
        "Help them sit down, leaning back with knees bent, and keep them calm.",
        "For an adult who is not allergic to aspirin, give one 300 mg aspirin tablet to chew slowly.",
        "If they have their own angina spray or tablets, help them take it.",
        "If they become unresponsive and stop breathing normally, start CPR."),
        listOf("Do not let them walk around or drive themselves to hospital."),
        "Signs include chest pain or pressure that may spread to the arm, jaw or back, breathlessness, sweating and feeling sick. Call # even if you are not sure."),
    Topic("Stroke", "stroke fast face arm speech paralysis falij", same(
        "Use FAST. Face: has one side drooped? Arms: can they raise both and keep them up? Speech: is it slurred or strange?",
        "Time: if you see any of these, call # at once.",
        "Note the time the signs started: doctors need it.",
        "Keep them comfortable and reassure them. If they become unresponsive but are breathing, turn them on their side."),
        listOf("Do not give food, drink or medicine: swallowing may be affected."),
        "Every minute counts: hospital treatment works best within a few hours."),
)

/** Topics whose name or keywords contain every word of [query]. */
fun search(query: String): List<Topic> {
    val words = query.lowercase().split(Regex("""[^a-z0-9]+""")).filter { it.isNotEmpty() }
    if (query.length > 60) fail("Keep the search short, like \"burn\" or \"snake\".")
    if (words.isEmpty()) return TOPICS
    return TOPICS.filter { t -> val hay = (t.name + " " + t.keywords).lowercase(); words.all { hay.contains(it) } }
}

fun buildSpec() = AppSpec(
    title = "First Aid Guide (offline)",
    tagline = "Steps for common emergencies",
    fields = listOf(
        Field("topic", "Emergency", FieldType.SELECT, TOPICS[0].name, options = TOPICS.map { it.name }),
        Field("age", "Who needs help", FieldType.SELECT, AGES[0], options = AGES),
        Field("search", "Or search", FieldType.TEXT, "", help = "A word like burn, snake, fit or nakseer. The first match is shown."),
        Field("number", "Emergency number", FieldType.TEXT, "1122", help = "Rescue 1122 in Pakistan; Edhi is 115. Change it when abroad."),
    ),
) { v ->
    val number = v["number"].orEmpty().trim()
    if (!Regex("""^\d{2,6}$""").matches(number)) fail("Enter the emergency number as 2 to 6 digits, like 1122.")
    val age = AGES.indexOf(v["age"]).takeIf { it >= 0 } ?: fail("Pick who needs help.")
    val q = v["search"].orEmpty().trim()
    val found = search(q)
    val topic = if (q.isEmpty()) TOPICS.firstOrNull { it.name == v["topic"] } ?: fail("Pick an emergency.") else found.firstOrNull()
    fun n(s: String) = s.replace("#", number)
    if (topic == null) return@AppSpec Output(
        items = listOf("Search" to "Nothing matches \"$q\". Try another word, or clear the search and pick from the list.", "Call" to number),
        columns = listOf("Emergency"), rows = TOPICS.map { listOf(it.name) })
    val steps = topic.steps(age)
    Output(
        items = listOf(
            "Emergency" to topic.name + if (topic.name.startsWith("Not breathing") || topic.name == "Choking") " (${AGES[age].substringBefore(" (").lowercase()})" else "",
            "Do this first" to n(steps[0]),
            "Call" to "$number for an ambulance",
            "Get help" to n(topic.help),
        ),
        text = steps.mapIndexed { i, s -> "${i + 1}. ${n(s)}" }.joinToString("\n") + "\n\nDo not:\n" + topic.dont.joinToString("\n") { "- " + n(it) },
        columns = listOf("Matches", "First step"),
        rows = found.map { listOf(it.name, n(it.steps(age)[0])) },
        note = "Based on IFRC 2020 first aid guidelines, AHA and Resuscitation Council UK CPR and choking guidance, and WHO advice on snakebite, rabies and ORS. " +
            "A guide for the first minutes, not a replacement for trained help or a first aid course.",
    )
}
