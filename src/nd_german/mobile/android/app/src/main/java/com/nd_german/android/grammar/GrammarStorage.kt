package com.nd_german.android.grammar

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteException
import java.io.File

/** The same relational grammar tables used by the desktop application. */
data class GrammarData(
    val verbs: Map<String, Map<String, Any?>>,
    val auxiliaries: Map<String, String>,
    val nouns: Map<String, Map<String, String>>,
    val adjectives: Map<String, String>,
)

internal class GrammarStorage(private val context: Context) {
    fun load(): GrammarData {
        val working = File(context.filesDir, "dictionary.sqlite3")
        if (working.isFile) {
            try {
                return read(working)
            } catch (_: SQLiteException) {
                // Older private installations can have a pre-migration dictionary.
            }
        }
        // Never replace a personal dictionary to obtain grammar data.
        // The packaged snapshot is available even on a fresh offline install.
        val temp = File.createTempFile("grammar-seed-", ".sqlite3", context.cacheDir)
        try {
            context.assets.open("dictionary.sqlite3").use { input ->
                temp.outputStream().use(input::copyTo)
            }
            return read(temp)
        } finally {
            temp.delete()
        }
    }

    private fun read(file: File): GrammarData =
        SQLiteDatabase.openDatabase(file.absolutePath, null, SQLiteDatabase.OPEN_READONLY).use { db ->
            val verbs = linkedMapOf<String, MutableMap<String, Any?>>()
            db.rawQuery("SELECT infinitive,field,position,value FROM grammar_verb_forms ORDER BY infinitive,field,position", null).use { c ->
                while (c.moveToNext()) {
                    val record = verbs.getOrPut(c.getString(0)) { linkedMapOf() }
                    val field = c.getString(1)
                    val position = c.getInt(2)
                    if (position == -1) record[field] = c.getString(3)
                    else {
                        @Suppress("UNCHECKED_CAST")
                        val values = record.getOrPut(field) { mutableListOf<String>() } as MutableList<String>
                        check(position == values.size) { "Invalid grammar form ordering" }
                        values.add(c.getString(3))
                    }
                }
            }
            fun pairs(sql: String): Map<String, String> = linkedMapOf<String, String>().apply {
                db.rawQuery(sql, null).use { c ->
                    while (c.moveToNext()) put(c.getString(0), c.getString(1))
                }
            }
            val nouns = linkedMapOf<String, MutableMap<String, String>>()
            db.rawQuery("SELECT noun,field,value FROM grammar_noun_forms", null).use { c ->
                while (c.moveToNext()) nouns.getOrPut(c.getString(0)) { linkedMapOf() }[c.getString(1)] = c.getString(2)
            }
            val adjectives = pairs("SELECT adjective,stem FROM grammar_adjective_stems")
            val auxiliaries = pairs("SELECT infinitive,auxiliary FROM grammar_auxiliaries")
            check(verbs.isNotEmpty() && nouns.isNotEmpty() && adjectives.isNotEmpty()) { "Incomplete local grammar data" }
            GrammarData(verbs, auxiliaries, nouns, adjectives)
        }
}
