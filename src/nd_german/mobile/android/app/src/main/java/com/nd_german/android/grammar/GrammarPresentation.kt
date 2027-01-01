package com.nd_german.android.grammar

/** Display-only matrices; all forms come from the existing grammar engine. */
data class GrammarMatrix(
    val title: String?,
    val headers: List<String>,
    val rows: List<List<String>>,
)

enum class VerbTextRole { PRONOUN, VERB, PLAIN }
data class VerbTextPart(val text: String, val role: VerbTextRole)

object GrammarPresentation {
    private fun selected(value: String, options: List<String>) =
        if (value == "Alle") options else listOf(value)

    private fun shortCase(value: String) = when (value) {
        "Nominativ" -> "Nom."
        "Akkusativ" -> "Akk."
        "Dativ" -> "Dat."
        "Genitiv" -> "Gen."
        else -> value
    }

    private fun shortGender(value: String) = when (value) {
        "Maskulin" -> "Mask."
        "Feminin" -> "Fem."
        "Neutrum" -> "Neutr."
        else -> value
    }

    private fun shortPerson(value: String) = when (value) {
        "sie (Singular, feminin)" -> "sie (Sg.)"
        "sie (Plural)" -> "sie (Pl.)"
        "Sie (Höflichkeitsform)" -> "Sie (höfl.)"
        else -> value
    }

    private fun genderMatrix(
        title: String?,
        cases: List<String>,
        genders: List<String>,
        form: (String, String) -> String,
    ) = GrammarMatrix(
        title,
        listOf("Kasus") + genders.map(::shortGender),
        cases.map { c -> listOf(shortCase(c)) + genders.map { g -> form(c, g) } },
    )

    fun articles(type: String, case: String, gender: String): List<GrammarMatrix> {
        val cases = selected(case, GrammarTables.cases)
        val genders = selected(gender, GrammarTables.genders)
        return selected(type, GrammarTables.articles.keys.toList()).map { t ->
            val table = GrammarTables.articles.getValue(t)
            genderMatrix(t.takeIf { type == "Alle" }, cases, genders) { c, g ->
                table.getValue(c)[GrammarTables.genders.indexOf(g)]
            }
        }
    }

    fun pronouns(type: String, case: String, gender: String, owner: String, person: String): List<GrammarMatrix> {
        val cases = selected(case, GrammarTables.cases)
        val genders = selected(gender, GrammarTables.genders)
        return when (type) {
            "Personalpronomen", "Reflexivpronomen" -> {
                val table = if (type == "Personalpronomen") GrammarTables.personal else GrammarTables.reflexive
                val validCases = cases.filter { it in table }
                if (validCases.isEmpty()) emptyList() else listOf(GrammarMatrix(
                    null,
                    listOf("Person") + validCases.map(::shortCase),
                    selected(person, GrammarTables.persons).map { p ->
                        listOf(shortPerson(p)) + validCases.map { c ->
                            table.getValue(c)[GrammarTables.persons.indexOf(p)]
                        }
                    },
                ))
            }
            "Possessivartikel", "Possessivpronomen" ->
                selected(owner, GrammarTables.persons).map { o ->
                    genderMatrix(shortPerson(o).takeIf { owner == "Alle" }, cases, genders) { c, g ->
                        if (type == "Possessivartikel") GrammarTables.possessiveArticle(o, c, g)
                        else GrammarTables.possessivePronoun(o, c, g)
                    }
                }
            else -> {
                val table = GrammarTables.pronounDeclensions.getValue(type)
                listOf(genderMatrix(null, cases, genders) { c, g ->
                    table.getValue(c)[GrammarTables.genders.indexOf(g)]
                })
            }
        }
    }

    fun adjectives(
        forms: List<AdjectiveRow>, type: String, detected: String?, case: String, gender: String, endingsOnly: Boolean,
    ): List<GrammarMatrix> {
        val automatic = type == "Automatisch (nach Begleiter)"
        val types = if (automatic) detected?.let(::listOf) ?: GrammarTables.adjectiveEndings.keys.toList()
                    else listOf(type)
        val cases = selected(case, GrammarTables.cases)
        val genders = selected(gender, GrammarTables.genders)
        val lookup = forms.associateBy { Triple(it.declension, it.case, it.gender) }
        return types.map { t ->
            genderMatrix(t.takeIf { automatic && types.size > 1 }, cases, genders) { c, g ->
                if (endingsOnly) "-" + GrammarTables.adjectiveEndings.getValue(t).getValue(c)[GrammarTables.genders.indexOf(g)]
                else lookup[Triple(t, c, g)]?.form ?: "—"
            }
        }
    }

    fun noun(result: NounResult) = GrammarMatrix(
        null, listOf("Kasus", "Singular", "Plural"),
        result.rows.map { row ->
            fun form(value: String, ending: String) =
                if (ending.isBlank() || ending == "—") value else "$value\n($ending)"
            listOf(shortCase(row.case), form(row.singular, row.singularEnding), form(row.plural, row.pluralEnding))
        }
    )

    private val pronounTokens = setOf(
        "ich", "du", "er", "sie", "es", "er/sie/es", "wir", "ihr", "mich", "dich",
        "sich", "uns", "euch", "mir", "dir", "ihm", "ihm/ihr/ihm", "ihnen",
    )
    private val tokenPattern = Regex("\\s+|\\S+")

    /** Style exact tokens, preserving all whitespace, punctuation and separable particles. */
    fun verbTextParts(line: String): List<VerbTextPart> = tokenPattern.findAll(line).map { match ->
        val token = match.value
        val word = token.trimEnd('!', '.', '?', ',', ';', ':').lowercase(java.util.Locale.ROOT)
        val role = when {
            token.isBlank() || word in setOf("von", "zu") -> VerbTextRole.PLAIN
            word in pronounTokens -> VerbTextRole.PRONOUN
            else -> VerbTextRole.VERB
        }
        VerbTextPart(token, role)
    }.toList()
}
