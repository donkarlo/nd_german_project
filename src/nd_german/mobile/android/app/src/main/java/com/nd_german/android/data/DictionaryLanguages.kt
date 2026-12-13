package com.nd_german.android.data

val dictionaryLanguages = listOf("german", "english", "persian", "penglish")

object DictionaryLanguages {
    data class Rank(val priority: Int, val length: Int)
    private val senseSeparator = Regex("[;؛,،]")
    fun rank(entry: DictionaryEntry, query: String, languages: Set<String>): Rank? {
        var best: Rank? = null
        fun offer(priority: Int, length: Int) {
            val current = best
            if (current == null || priority < current.priority || (priority == current.priority && length < current.length)) {
                best = Rank(priority, length)
            }
        }
        for (language in languages) {
            val q = if (language == "english" && entry.role == "verb") query.removePrefix("to ") else query
            val values = when (language) {
                "german" -> listOf(entry.headwordNorm, entry.lexemeNorm)
                "english" -> listOf(entry.english) + entry.english.split(senseSeparator)
                "persian" -> listOf(entry.persian) + entry.persian.split(senseSeparator)
                "penglish" -> listOf(entry.penglish) + entry.penglish.split(senseSeparator)
                else -> emptyList()
            }
            if (q.isBlank()) continue
            for (raw in values) {
                var value = DictionaryText.normalize(raw)
                if (language == "english" && entry.role == "verb") value = value.removePrefix("to ")
                if (value.isBlank()) continue
                when {
                    value == q -> offer(0, value.length)
                    value.startsWith(q) -> offer(2, value.length)
                    " $q " in " $value " -> offer(3, value.length)
                    q in value -> offer(4, value.length)
                }
            }
            if (language == "german") {
                val family = entry.explicitField("Wortfamilie").split(senseSeparator).map(DictionaryText::normalize)
                if (q in family) offer(1, entry.lexemeNorm.length)
                val definition = DictionaryText.normalize(entry.explicitField("Bedeutung"))
                if (q in definition) offer(5, definition.length)
            }
        }
        return best
    }

    private val germanLabels = setOf("bedeutung", "definition", "german", "synonyme", "antonyme", "verwendung", "gebrauch", "kollokation", "wortfamilie")
    val grammarLabels = setOf("plural", "genitiv", "rektion", "komparativ", "superlativ")
    fun visibleDetail(line: String, languages: Set<String>): String? {
        val label = line.substringBefore(':').trim().lowercase(java.util.Locale.ROOT)
        if (label in germanLabels && "german" !in languages) return null
        if (label == "ex") {
            val value = line.substringAfter(':').trim()
            val separator = value.lastIndexOf(": ")
            return when {
                "german" in languages && "english" in languages -> line
                "german" in languages -> "ex: " + if (separator >= 0) value.substring(0, separator) else value
                "english" in languages && separator >= 0 -> "ex: " + value.substring(separator + 2)
                else -> null
            }
        }
        return line
    }
}
