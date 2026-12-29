package com.nd_german.android.data

val dictionaryLanguages = listOf("german", "english", "persian", "penglish")

object DictionaryLanguages {
    data class Rank(val priority: Int, val length: Int)
    private val senseSeparator = Regex("[;؛,،]")
    private val searchableLabels = setOf("english", "persian", "penglish", "wortfamilie", "bedeutung")
    data class PreparedEntry(
        val index: Int,
        val role: String,
        val headwordNorm: String,
        val lexemeNorm: String,
        val values: Map<String, List<String>>,
        val family: List<String>,
        val definition: String,
        val haystacks: Map<String, String>,
    )

    /** Parse each lexical field once instead of repeatedly scanning all raw details. */
    fun prepare(index: Int, raw: String, headwordNorm: String, lexemeNorm: String,
                translation: String, role: String): PreparedEntry {
        val fields = mutableMapOf<String, String>()
        raw.lineSequence().drop(1).forEach { line ->
            val colon = line.indexOf(':')
            if (colon > 0) {
                val label = line.substring(0, colon).trim().lowercase(java.util.Locale.ROOT)
                if (label in searchableLabels && label !in fields)
                    fields[label] = line.substring(colon + 1).trim()
            }
        }
        fun senses(value: String, english: Boolean = false): List<String> =
            (listOf(value) + value.split(senseSeparator)).map {
                val normalized = DictionaryText.normalize(it)
                if (english && role == "verb") normalized.removePrefix("to ") else normalized
            }.filter(String::isNotBlank).distinct()
        val values = mapOf(
            "german" to listOf(DictionaryText.normalize(headwordNorm), DictionaryText.normalize(lexemeNorm)).distinct(),
            "english" to senses(fields["english"].orEmpty().ifBlank { translation }, true),
            "persian" to senses(fields["persian"].orEmpty()),
            "penglish" to senses(fields["penglish"].orEmpty()),
        )
        val family = fields["wortfamilie"].orEmpty().split(senseSeparator)
            .map(DictionaryText::normalize).filter(String::isNotBlank)
        val definition = DictionaryText.normalize(fields["bedeutung"].orEmpty())
        val haystacks = values.mapValues { (lang, words) ->
            (if (lang == "german") words + family + definition else words).joinToString("\u0000")
        }
        return PreparedEntry(index, role, headwordNorm, lexemeNorm, values, family, definition, haystacks)
    }

    fun rank(entry: DictionaryEntry, query: String, languages: Set<String>): Rank? =
        rank(prepare(entry.index, entry.raw, entry.headwordNorm, entry.lexemeNorm, entry.translation, entry.role),
            query, languages)

    fun rank(entry: PreparedEntry, query: String, languages: Set<String>): Rank? {
        var best: Rank? = null
        fun offer(priority: Int, length: Int) {
            val current = best
            if (current == null || priority < current.priority || (priority == current.priority && length < current.length)) {
                best = Rank(priority, length)
            }
        }
        for (language in languages) {
            val q = if (language == "english" && entry.role == "verb") query.removePrefix("to ") else query
            if (q.isBlank()) continue
            for (value in entry.values[language].orEmpty()) {
                when {
                    value == q -> offer(0, value.length)
                    " $q " in " $value " -> offer(1, value.length)
                    value.startsWith(q) -> offer(3, value.length)
                    q in value -> offer(4, value.length)
                }
            }
            if (language == "german") {
                if (q in entry.family) offer(2, entry.lexemeNorm.length)
                if (q in entry.definition) offer(5, entry.definition.length)
            }
        }
        return best
    }

    fun exactHeadPriority(entry: PreparedEntry, rank: Rank, query: String, languages: Set<String>): Int {
        if ("german" !in languages || rank.priority != 0) return 2
        return when (query) {
            entry.headwordNorm -> 0
            entry.lexemeNorm -> 1
            else -> 2
        }
    }

    /** Prefix and whole-token index plus complete, lexical-only substring fallback.
     * The exact ranking is shared with the existing multilingual search.
     */
    class SearchIndex(private val entries: List<PreparedEntry>) {
        private data class Term(val text: String, val position: Int)
        private data class Match(val rank: Rank, val position: Int)
        private val prefixes = dictionaryLanguages.associateWith { lang ->
            buildList<Term> {
                entries.forEachIndexed { pos, entry ->
                    val values = entry.values[lang].orEmpty() +
                        if (lang == "german") entry.family else emptyList()
                    values.filter(String::isNotBlank).distinct().forEach { add(Term(it, pos)) }
                }
            }.sortedWith(compareBy<Term> { it.text }.thenBy { it.position })
        }

        private val tokens = dictionaryLanguages.associateWith { lang ->
            buildMap<String, MutableSet<Int>> {
                this@SearchIndex.entries.forEachIndexed { pos, entry ->
                    val values = entry.values[lang].orEmpty() +
                        if (lang == "german") entry.family else emptyList()
                    values.flatMap { it.split(' ') }.filter(String::isNotBlank).distinct()
                        .forEach { getOrPut(it) { mutableSetOf() }.add(pos) }
                }
            }
        }

        private fun lowerBound(terms: List<Term>, query: String): Int {
            var low = 0
            var high = terms.size
            while (low < high) {
                val middle = (low + high) / 2
                if (terms[middle].text < query) low = middle + 1 else high = middle
            }
            return low
        }

        fun search(query: String, languages: Set<String>, limit: Int, check: () -> Unit = {}): List<Int> {
            if (query.isBlank() || languages.isEmpty() || limit <= 0) return emptyList()
            val direct = HashSet<Int>()
            for (language in languages) {
                val terms = prefixes[language].orEmpty()
                val queries = if (language == "english" && query.startsWith("to "))
                    listOf(query, query.removePrefix("to ")) else listOf(query)
                for (q in queries) {
                    if (q.isBlank()) continue
                    var position = lowerBound(terms, q)
                    while (position < terms.size && terms[position].text.startsWith(q)) {
                        check()
                        direct.add(terms[position++].position)
                    }
                    direct.addAll(tokens[language]?.get(q).orEmpty())
                }
            }
            val comparator = compareBy<Match> { it.rank.priority }
                .thenBy { exactHeadPriority(entries[it.position], it.rank, query, languages) }
                .thenBy { if (query.startsWith("to ") && entries[it.position].role == "verb") 0 else 1 }
                .thenBy { it.rank.length }
                .thenBy { entries[it.position].headwordNorm }
                .thenBy { entries[it.position].index }
            val best = java.util.PriorityQueue(maxOf(1, limit), comparator.reversed())
            var directCount = 0
            fun offer(position: Int) {
                val rank = rank(entries[position], query, languages) ?: return
                if (rank.priority <= 3) directCount++
                val match = Match(rank, position)
                if (best.size < limit) best.add(match)
                else if (comparator.compare(match, best.peek()) < 0) {
                    best.poll()
                    best.add(match)
                }
            }
            direct.forEach { check(); offer(it) }
            if (' ' in query || directCount < limit) {
                entries.forEachIndexed { pos, entry ->
                    check()
                    if (pos !in direct && languages.any { lang ->
                        val q = if (lang == "english" && entry.role == "verb") query.removePrefix("to ") else query
                        q.isNotBlank() && q in entry.haystacks[lang].orEmpty()
                    }) offer(pos)
                }
            }
            return best.sortedWith(comparator).map { entries[it.position].index }
        }
    }

    private val germanLabels = setOf("bedeutung", "definition", "german", "synonyme", "antonyme", "verwendung", "gebrauch", "kollokation", "wortfamilie")
    private val grammarLabels = setOf("plural", "genitiv", "komparativ", "superlativ")
    private val rektionLabel = Regex("""rektion(?:\s+(\d+))?(?:\s*\[[^\]]+\])?""", RegexOption.IGNORE_CASE)

    fun detailGroups(lines: List<String>): Pair<List<String>, List<String>> {
        val grammar = mutableListOf<String>()
        val rektions = mutableListOf<Pair<Int, String>>()
        val rest = mutableListOf<String>()
        for (line in lines) {
            if (line.isBlank()) continue
            val label = line.substringBefore(':').trim().lowercase(java.util.Locale.ROOT)
            val match = rektionLabel.matchEntire(label)
            when {
                match != null -> rektions.add((match.groupValues[1].toIntOrNull() ?: 1) to line)
                label in grammarLabels -> grammar.add(line)
                else -> rest.add(line)
            }
        }
        grammar.addAll(rektions.sortedBy { it.first }.map { it.second })
        return grammar to rest
    }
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
