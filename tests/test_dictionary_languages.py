from dictionary_core import parse_entry
from dictionary_languages import rank, visible_detail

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
