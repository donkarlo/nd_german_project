#!/usr/bin/env python3
"""Apply a reviewed, identity-checked noun translation correction batch.

No generic stem deletion or machine translation is used.  The curated plan
contains one independently checked Persian/Penglish pair per entry.  Existing
grammar tables, examples and entry IDs are retained except that the explicitly
reviewed verbal phrases receive the correct role and lose bogus noun forms.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime
import hashlib
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "nd_german"))
from dictionary_core import normalize_text, split_first_line, parse_entry

DB = Path.home() / "Dropbox/repo/data/nd_german_project/dictionary.sqlite3"
PLAN = ROOT / "tools/translation_reviews/noun_nominal_20261231.tsv"

def field(raw, label):
    match = re.search(r"^" + re.escape(label) + r":[ \t]*([^\n]*)", raw, re.M | re.I)
    return match.group(1).strip() if match else ""

def replace_field(raw, label, value, *, required=True):
    pattern = re.compile(r"^" + re.escape(label) + r":[ \t]*[^\n]*", re.M | re.I)
    found = list(pattern.finditer(raw))
    if len(found) > 1:
        raise ValueError(f"Duplicated field {label}")
    if not found:
        if required:
            raise ValueError(f"Missing field {label}")
        lines = raw.splitlines()
        lines.insert(4, f"{label}: {value}")
        return "\n".join(lines)
    return pattern.sub(lambda _: f"{label}: {value}", raw, count=1)

def new_raw(old, item):
    raw = replace_field(old, "Persian", item["persian"])
    raw = replace_field(raw, "Penglish", item["penglish"])
    if item["english"]:
        raw = replace_field(raw, "English", item["english"])
        lines = raw.splitlines()
        left, _ = split_first_line(lines[0])
        lines[0] = f"{left}: {item['english']}"
        raw = "\n".join(lines)
    role = item["target_role"]
    if role == "phrase":
        lines = raw.splitlines()
        left, translation = split_first_line(lines[0])
        lines[0] = f"{left} (Phrase): {translation}"
        # Genitive and plural fields came from misclassifying the full sentence.
        lines = [line for line in lines if not re.match(r"^(?:Genitiv|Plural):", line, re.I)]
        raw = "\n".join(lines)
        raw = replace_field(raw, "Grammatical role", "Wortverbindung / Phrase", required=False)
    elif role == "verb":
        raw = raw.replace("(Substantiv)", "(Verb)", 1)
        raw = re.sub(r"^Verwendung:[^\n]*\n", "", raw, flags=re.M)
        raw = replace_field(raw, "Bedeutung", "(veraltet, dichterisch) sein, existieren, gegenwärtig sein.")
        raw = replace_field(raw, "Grammatical role", "Verb (veraltet, dichterisch)", required=False)
    return raw

def prepare(conn):
    records = list(csv.DictReader(PLAN.open(encoding="utf-8"), delimiter="\t"))
    changes = []
    for item in records:
        idx = int(item["entry_index"])
        row = conn.execute("SELECT entry_index,headword,role,raw,first_line,translation,headword_norm,lexeme_norm,translation_norm,search_norm FROM entries WHERE entry_index=?", (idx,)).fetchone()
        if row is None or row["headword"] != item["headword"]:
            raise RuntimeError(f"Entry identity changed: {idx}, {item['headword']}")
        if hashlib.sha256(row["raw"].encode()).hexdigest() != item["old_sha256"]:
            raise RuntimeError(f"Original entry changed: {idx}, {item['headword']}; review again")
        if row["role"] != "noun":
            raise RuntimeError(f"Unexpected original role: {idx}, {row['role']}")
        raw = new_raw(row["raw"], item)
        # Reuse the application's parser and normalizer; require same headword.
        parsed = parse_entry(raw)
        if parsed.headword != row["headword"] or parsed.role != item["target_role"]:
            raise RuntimeError(f"Unexpected parsed identity: {idx}, {parsed.headword}, {parsed.role}, expected {row['headword']}, {item['target_role']}")
        if len(item["persian"].split(";")) != len(item["penglish"].split(";")):
            raise RuntimeError(f"Unmatched Persian/Penglish senses: {idx}")
        changes.append((row, parsed))
    return changes

def apply():
    backup_dir = Path.home() / ".local/state/nd_german/backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"dictionary.before_noun_nominal_{datetime.now():%Y%m%d_%H%M%S}.sqlite3"
    if backup_path.exists():
        raise FileExistsError(backup_path)
    with sqlite3.connect(DB, timeout=30) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA foreign_keys=ON")
        changes = prepare(conn)
        print("Review validated:", len(changes), dict(Counter(e.role for _,e in changes)), flush=True)
        with sqlite3.connect(backup_path) as backup:
            conn.backup(backup)
        print("Backup:", backup_path, flush=True)
        before_count = conn.execute("SELECT count(*) FROM entries").fetchone()[0]
        before_fk = [tuple(row) for row in conn.execute("PRAGMA foreign_key_check")]
        before_grammar = {table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in
                          ("grammar_verbs","grammar_verb_forms","grammar_auxiliaries","grammar_noun_forms","grammar_adjective_stems","verb_valency_patterns","verb_valency_arguments")}
        conn.execute("BEGIN IMMEDIATE")
        try:
            # Protect against the app or Dropbox changing a row after the backup.
            changes = prepare(conn)
            for row, e in changes:
                idx = row["entry_index"]
                conn.execute("""UPDATE entries SET raw=?,first_line=?,role=?,translation=?,translation_norm=?,search_norm=?
                                WHERE entry_index=?""", (e.raw,e.first_line,e.role,e.translation,e.translation_norm,e.search_norm,idx))
                conn.execute("DELETE FROM entries_fts WHERE rowid=?", (idx,))
                conn.execute("""INSERT INTO entries_fts(rowid,headword_norm,lexeme_norm,translation_norm,search_norm)
                    SELECT entry_index,headword_norm,lexeme_norm,translation_norm,search_norm FROM entries WHERE entry_index=?""",(idx,))
                # Keep the existing Rektion patterns and their IDs when a noun was
                # really a phrase; never rebuild/overwrite unrelated Rektion.
                if e.role != row["role"]:
                    old_key = row["role"]+"|"+row["headword_norm"]
                    new_key = e.role+"|"+row["headword_norm"]
                    existing = conn.execute("SELECT * FROM verb_valency_entries WHERE entry_key=?", (old_key,)).fetchone()
                    if existing:
                        if existing["entry_index_snapshot"] != idx or conn.execute("SELECT 1 FROM verb_valency_entries WHERE entry_key=?", (new_key,)).fetchone():
                            raise RuntimeError(f"Valency role collision for {idx}")
                        conn.execute("""INSERT INTO verb_valency_entries(entry_key,headword_norm,headword,dictionary_role,entry_index_snapshot,is_phrase)
                                         VALUES (?,?,?,?,?,?)""", (new_key,row["headword_norm"],row["headword"],e.role,idx,int(e.role=="phrase")))
                        conn.execute("UPDATE verb_valency_patterns SET entry_key=? WHERE entry_key=?", (new_key,old_key))
                        conn.execute("DELETE FROM verb_valency_entries WHERE entry_key=?", (old_key,))
            if conn.execute("SELECT count(*) FROM entries").fetchone()[0] != before_count:
                raise RuntimeError("Entry count changed")
            if conn.execute("SELECT count(*) FROM entries_fts").fetchone()[0] != before_count:
                raise RuntimeError("FTS count mismatch")
            if set(tuple(row) for row in conn.execute("PRAGMA foreign_key_check")) != set(before_fk):
                raise RuntimeError("Foreign keys changed")
            for table, count in before_grammar.items():
                if conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != count:
                    raise RuntimeError(f"Unrequested changes in {table}")
            for row,e in changes:
                check = conn.execute("""SELECT f.translation_norm, f.search_norm, e.translation_norm, e.search_norm
                        FROM entries_fts f JOIN entries e ON f.rowid=e.entry_index WHERE e.entry_index=?""",(row["entry_index"],)).fetchone()
                if not check or check[0]!=check[2] or check[1]!=check[3]:
                    raise RuntimeError(f"FTS differs: {row['entry_index']}")
            assert conn.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        report = PLAN.with_name("noun_nominal_20261231_applied.tsv")
        with report.open("w",encoding="utf-8",newline="") as out:
            w=csv.writer(out,delimiter="\t",lineterminator="\n")
            w.writerow(["entry_index","headword","old_role","new_role","old_persian","new_persian","old_penglish","new_penglish","old_english","new_english"])
            for row,e in changes:
                w.writerow([row["entry_index"],row["headword"],row["role"],e.role,field(row["raw"],"Persian"),field(e.raw,"Persian"),field(row["raw"],"Penglish"),field(e.raw,"Penglish"),field(row["raw"],"English"),field(e.raw,"English")])
        print("Committed:",len(changes),"total entries:",before_count,"integrity: ok","FTS: verified","grammar/valency: preserved",flush=True)
        print("Report:",report,flush=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--apply",action="store_true")
    args=cli.parse_args()
    if args.apply:
        apply()
    else:
        with sqlite3.connect("file:"+str(DB)+"?mode=ro",uri=True) as conn:
            conn.row_factory=sqlite3.Row
            changes=prepare(conn)
            print("DRY RUN:",len(changes),dict(Counter(e.role for _,e in changes)))
