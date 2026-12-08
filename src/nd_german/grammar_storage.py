"""Shared relational store for curated German grammar exceptions."""
from pathlib import Path
import sqlite3
from contextlib import closing

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS grammar_verbs (infinitive TEXT PRIMARY KEY)",
    """CREATE TABLE IF NOT EXISTS grammar_verb_forms (
       infinitive TEXT NOT NULL REFERENCES grammar_verbs(infinitive) ON DELETE CASCADE,
       field TEXT NOT NULL, position INTEGER NOT NULL CHECK(position BETWEEN -1 AND 5),
       value TEXT NOT NULL, PRIMARY KEY(infinitive,field,position))""",
    "CREATE TABLE IF NOT EXISTS grammar_auxiliaries (infinitive TEXT PRIMARY KEY, auxiliary TEXT NOT NULL CHECK(auxiliary IN ('haben','sein')))",
    """CREATE TABLE IF NOT EXISTS grammar_noun_forms (
       noun TEXT NOT NULL, field TEXT NOT NULL, value TEXT NOT NULL,
       PRIMARY KEY(noun,field))""",
    "CREATE TABLE IF NOT EXISTS grammar_adjective_stems (adjective TEXT PRIMARY KEY, stem TEXT NOT NULL)",
)

def read_grammar(path):
    """Read the same curated rows used by the Android grammar engine."""
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        verbs = {}
        for verb, field, position, value in db.execute(
            "SELECT infinitive,field,position,value FROM grammar_verb_forms ORDER BY infinitive,field,position"
        ):
            record = verbs.setdefault(verb, {})
            if position == -1:
                record[field] = value
            else:
                record.setdefault(field, []).append(value)
        auxiliaries = dict(db.execute("SELECT infinitive,auxiliary FROM grammar_auxiliaries"))
        nouns = {}
        for noun, field, value in db.execute("SELECT noun,field,value FROM grammar_noun_forms"):
            nouns.setdefault(noun, {})[field] = value
        adjectives = dict(db.execute("SELECT adjective,stem FROM grammar_adjective_stems"))
        if not (verbs and nouns and adjectives):
            raise ValueError("Incomplete local grammar data")
        return verbs, auxiliaries, nouns, adjectives

def migrate_grammar(path, data_dir):
    """One-time import from the original curated files; never touch dictionary entries."""
    import yaml
    from conjugation_core import VerbRecord
    from noun_core import load_irregular_nouns
    from grammar_core import load_irregular_adjective_stems
    path, data_dir = Path(path), Path(data_dir)
    verbs = yaml.safe_load((data_dir / 'irregular_verbs.yaml').read_text(encoding='utf-8'))
    nouns = load_irregular_nouns(data_dir / 'irregular_nouns.yaml')
    adjectives = load_irregular_adjective_stems(data_dir / 'irregular_adjectives.yaml')
    for key, record in verbs['verbs'].items():
        VerbRecord.from_mapping(key, record)
    with sqlite3.connect(path, timeout=15) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        for sql in SCHEMA: db.execute(sql)
        if db.execute("SELECT COUNT(*) FROM grammar_verbs").fetchone()[0]:
            raise ValueError('Grammar already imported; refusing to overwrite curated SQLite data')
        for key, record in verbs['verbs'].items():
            db.execute("INSERT INTO grammar_verbs VALUES (?)", (key,))
            for field, value in record.items():
                rows = [(key,field,i,str(v)) for i,v in enumerate(value)] if isinstance(value,list) else [(key,field,-1,str(value))]
                db.executemany("INSERT INTO grammar_verb_forms VALUES (?,?,?,?)",rows)
        db.executemany("INSERT INTO grammar_auxiliaries VALUES (?,?)",verbs['auxiliary_overrides'].items())
        db.executemany("INSERT INTO grammar_noun_forms VALUES (?,?,?)",((n,k,v) for n,r in nouns.items() for k,v in r.items()))
        db.executemany("INSERT INTO grammar_adjective_stems VALUES (?,?)",adjectives.items())
    actual = read_grammar(path)
    assert actual == (verbs['verbs'],verbs['auxiliary_overrides'],nouns,adjectives)
    return tuple(map(len,actual))
