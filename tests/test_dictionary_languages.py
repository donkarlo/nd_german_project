from dictionary_core import parse_entry
from dictionary_languages import rank, visible_detail, result_sort_key, detail_groups

def make(word, en, fa, pe):
    return parse_entry(f"{word} (Verb): {en}\nEnglish: {en}\nPersian: {fa}\nPenglish: {pe}\nBedeutung: Etwas sehen.")

def test_language_scope_and_exact_senses():
    e = make("hören", "to hear; to listen", "شنیدن؛ گوش دادن", "shenidan; goosh dadan")
    assert rank(e, "hear", {"english"})[0] == 0
    assert rank(e, "to listen", {"english"})[0] == 0
    assert rank(e, "شنیدن", {"persian"})[0] == 0
    assert rank(e, "shenidan", {"penglish"})[0] == 0
    assert rank(e, "shenidan", {"english", "german"}) is None
    assert rank(e, "sehen", {"german"})[0] == 5
    assert rank(e, "sehen", {"english"}) is None

def test_full_word_before_substring():
    a = make("fahren", "to drive", "راندن", "randan")
    b = make("erfahren", "to learn", "آموختن", "amookhtan")
    assert rank(a, "fahren", {"german"}) < rank(b, "fahren", {"german"})

def test_language_visibility():
    assert visible_detail("Bedeutung: etwas hören", {"english"}) == ""
    assert visible_detail("ex: Ich höre.: I hear.", {"english"}) == "ex: I hear."
    assert visible_detail("Plural: die Häuser", {"english"}) == "Plural: die Häuser"


def test_explicit_word_family_before_unrelated_partial_matches():
    verb = make("backen", "to bake", "پختن", "pokhtan")
    baker = parse_entry("der Bäcker: baker\nEnglish: baker\nWortfamilie: backen; Bäckerei")
    unrelated = parse_entry("die Backe: cheek\nEnglish: cheek\nBedeutung: backen")
    compound = make("altbacken", "stale", "کهنه", "kohne")
    scores = [rank(e, "backen", {"german"}) for e in (verb, baker, compound, unrelated)]
    assert scores == sorted(scores)
    assert rank(baker, "backen", {"english"}) is None


def test_index_matches_exhaustive_rank_in_every_scope():
    from dictionary_languages import LanguageSearchIndex, LANGUAGES
    entries = [
        make("hören", "to hear; to listen", "شنیدن؛ گوش دادن", "shenidan; goosh dadan"),
        make("fahren", "to drive; to go", "راندن", "randan"),
        parse_entry("der Bäcker: baker\nEnglish: baker\nWortfamilie: backen; Bäckerei\nBedeutung: Etwas sehen."),
        make("backen", "to bake", "پختن", "pokhtan"),
        make("gehen", "to go home; to walk", "راه رفتن؛ رفتن", "rah raftan; raftan"),
        make("hallo", "hello", "سلام", "salam"),
    ] + [make("Haus" + str(i), "house " + str(i), "خانه", "khaneh") for i in range(35)]
    index = LanguageSearchIndex(entries)
    for query in ("ha", "haus", "house", "hello", "to go", "backen", "sehen", "chen", "سلام", "خانه", "shenidan", "raftan", "zzzz"):
        for languages in ({*LANGUAGES}, *({lang} for lang in LANGUAGES)):
            expected = []
            for i, entry in enumerate(entries):
                match = rank(entry, query, languages)
                if match is not None:
                    expected.append((*result_sort_key(entry, match, query, languages), i))
            expected.sort()
            assert index.search(query, languages, 20) == [item[-1] for item in expected[:20]], (query, languages)


def test_sqlite_snapshot_refresh_and_lexical_invalidation(tmp_path, monkeypatch):
    import sqlite3
    from dictionary_core import DictionaryIndex
    import dictionary_storage as storage
    from dictionary_languages import search_cached
    database = tmp_path / "dictionary.sqlite3"
    monkeypatch.setattr(storage, "_SOURCE_PATH", database)
    monkeypatch.setattr(storage, "_SQLITE_PATH", database)
    with sqlite3.connect(database) as connection:
        storage._create_schema(connection)
        storage._insert_entry(connection, 0, make("hallo", "hello", "سلام", "salam"))
    index = DictionaryIndex([])
    assert [entry.headword for entry in search_cached(index, "hello", {"english"}, 20)] == ["hallo"]
    assert not index.entries[0].trigrams
    # A same-count external edit must invalidate the search projection.
    with sqlite3.connect(database) as connection:
        storage._replace_entry_row(connection, 0, make("hallo", "greetings", "سلام", "salam"))
    assert [entry.headword for entry in search_cached(index, "greetings", {"english"}, 20)] == ["hallo"]
    assert not search_cached(index, "hello", {"english"}, 20)
    with sqlite3.connect(database) as connection:
        storage._insert_entry(connection, 1, make("gehen", "to go", "رفتن", "raftan"))
    assert [entry.headword for entry in search_cached(index, "go", {"english"}, 20)] == ["gehen"]
    assert len(index.entries) == 2


def test_sparse_sqlite_ids_never_edit_wrong_entry(tmp_path, monkeypatch):
    import sqlite3
    import pytest
    from dictionary_core import DictionaryIndex
    import dictionary_storage as storage
    from dictionary_languages import search_cached
    database = tmp_path / "sparse.sqlite3"
    monkeypatch.setattr(storage, "_SOURCE_PATH", database)
    monkeypatch.setattr(storage, "_SQLITE_PATH", database)
    monkeypatch.setattr(storage, "_FTS5", True)
    monkeypatch.setattr(storage, "_ENABLED", True)
    with sqlite3.connect(database) as connection:
        storage._create_schema(connection)
        storage._meta_set(connection, "sqlite_primary", "1")
        for row_id, name, english in [(0, "hallo", "hello"), (4, "gehen", "to go"), (9, "sehen", "to see")]:
            storage._insert_entry(connection, row_id, make(name, english, "سلام", "salam"))
    index = storage.sqlite_from_file(DictionaryIndex, database)
    assert storage.sqlite_row_id(index, 1) == 4
    result = search_cached(index, "go", {"english"}, 20)
    assert result[0] is index.entries[1]
    assert storage._sync_live_candidate_entries(index, [4])[4].headword == "gehen"
    updated = storage.sqlite_replace(index, database, 1, make("gehen", "to walk", "رفتن", "raftan").raw)
    assert updated.headword == "gehen"
    with sqlite3.connect(database) as connection:
        rows = connection.execute("SELECT entry_index,headword,raw FROM entries ORDER BY entry_index").fetchall()
        assert rows[0][1] == "hallo" and rows[2][1] == "sehen"
        assert rows[1][0] == 4 and "to walk" in rows[1][2]
        storage._replace_entry_row(connection, 4, make("gehen", "to leave", "رفتن", "raftan"))
    with pytest.raises(ValueError, match="changed in SQLite"):
        storage.sqlite_delete(index, database, 1)
    search_cached(index, "leave", {"english"}, 20)
    storage.sqlite_delete(index, database, 1)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT entry_index,headword FROM entries ORDER BY entry_index").fetchall() == [(0, "hallo"), (8, "sehen")]
    assert storage.sqlite_row_id(index, 1) == 8

def test_bare_verb_and_whole_word_before_similar():
    from dictionary_languages import LanguageSearchIndex
    entries = [parse_entry("das Leben: life"), make("lebendig", "alive", "", ""),
               make("erleben", "experience", "", ""),
               parse_entry("am Leben bleiben: survive"),
               make("leben", "live", "زندگی کردن", "zendegi kardan")]
    search = LanguageSearchIndex(entries)
    assert search.search("leben", {"german"}, 5) == [4, 0, 3, 1, 2]
    assert search.search("das leben", {"german"}, 1) == [0]


def test_numbered_rektions_are_one_ordered_group():
    lines = ["Rektion 3 [Thema]: über etwas [Akk.]", "Verwendung: schreiben",
             "Rektion: etwas [Akk.]", "Bedeutung: Text verfassen",
             "Rektion 2: an jemanden [Akk.]"]
    grammar, rest = detail_groups(lines)
    assert grammar == [lines[2], lines[4], lines[0]]
    assert rest == [lines[1], lines[3]]
