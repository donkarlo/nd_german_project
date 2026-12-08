# Local grammar data (0.1.5)

The authoritative dictionary is `../data/nd_german_project/dictionary.sqlite3`
(relative to the repository's parent). Desktop and both Android builds use
the same curated relational grammar data, not separate YAML assets.

Tables: grammar_verbs, grammar_verb_forms, grammar_auxiliaries,
grammar_noun_forms, grammar_adjective_stems. Scalar verb fields have
position -1; complete six-person lists use positions 0–5.

The original YAML files are retained as migration inputs only. For an older
dictionary that lacks the tables, run the migration once using Python 3.10+
with PyYAML, then the curated refinement:

    python tools/migrate_grammar_sqlite.py /path/to/dictionary.sqlite3
    python tools/refine_grammar_sqlite.py /path/to/dictionary.sqlite3

The migration refuses to overwrite an existing populated grammar store.
The refinement adds exact lexical records without replacing existing base records.
Android uses the local database; a private installation with an old database
can read grammar data from the packaged snapshot without replacing its dictionary.

Stored exact verb forms take precedence over prefix inheritance and estimated
regular forms. Dictionary text is not blindly promoted: the audit found
incorrect, ambiguous, and alternate forms. Run:

    python tools/audit_grammar.py /path/to/dictionary.sqlite3 /path/to/review.tsv

On 2026-12-07, 4,214 plain infinitive entries with parseable principal parts
were compared; after the corrections, 694 differences remain for review.
This is not a count of confirmed errors.

Tests:
    python -m pytest -q tests/test_grammar_storage.py tests/test_conjugation.py tests/test_grammar.py
    cd src/nd_german/mobile/android
    ./gradlew :app:bundlePlay :app:assemblePlay :app:assembleDebug --offline
    tests/run-grammar-regression.sh

The public app is local-only for educational data. Android pronunciation
selects an installed offline German voice; installation of such a voice is
an OS prerequisite. Ads and optional purchase entitlement use the network.
