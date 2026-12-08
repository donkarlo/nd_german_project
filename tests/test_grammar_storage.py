from pathlib import Path
import sqlite3

from conjugation_core import GermanConjugator, IrregularVerbDatabase
from grammar_storage import migrate_grammar, read_grammar

ROOT = Path(__file__).resolve().parents[1]

def test_sqlite_migration_and_legacy_equivalence(tmp_path):
    path = tmp_path / 'dictionary.sqlite3'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE entries (id INTEGER PRIMARY KEY, raw TEXT)')
        db.execute("INSERT INTO entries VALUES (1,'unchanged')")
    assert migrate_grammar(path, ROOT/'data') == (164,32,25,7)
    old = GermanConjugator(IrregularVerbDatabase.from_file(ROOT/'data'/'irregular_verbs.yaml'))
    new = GermanConjugator(IrregularVerbDatabase.from_sqlite(path))
    for word in list(old.database.records)+['überweisen','übernehmen','unterbrechen','aufstehen','übernachten']:
        assert old.conjugate(word) == new.conjugate(word)
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT raw FROM entries').fetchall() == [('unchanged',)]
        assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
    assert len(read_grammar(path)[0]) == 164
