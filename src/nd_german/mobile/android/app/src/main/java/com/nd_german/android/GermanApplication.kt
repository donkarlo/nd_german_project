package com.nd_german.android

import android.app.Application
import com.nd_german.android.data.DictionaryDatabase
import com.nd_german.android.grammar.GermanGrammar
import com.nd_german.android.monetization.MonetizationManager
import com.nd_german.android.sync.DictionarySyncManager

class GermanApplication : Application() {
    val database by lazy { DictionaryDatabase(this) }
    val grammar by lazy { GermanGrammar(this) }
    val syncManager by lazy { DictionarySyncManager(this, database) }
    val monetization by lazy { MonetizationManager(this) }
}
