#!/usr/bin/env python3
"""Read-only POS audit: possible infinitives inside noun translations.

Candidates require lexical review, never automatic suffix stripping.
This also catches pasted Penglish that still has an old verb gloss.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sqlite3
import unicodedata

DB = Path.home() / "Dropbox/repo/data/nd_german_project/dictionary.sqlite3"
FIELD = re.compile(r"^(Persian|Penglish):[ \t]*([^\n]*)", re.M | re.I)
ENDING = re.compile(r"(?:یدن|اندن|استن|شتن|ختن|فتن|ردن|زدن|دن|تن)$")
# These are nouns, not verbs, despite similar endings. Analyze complete tokens.
NOMINAL_ENDINGS = {
    "بدن", "گردن", "متن", "تن", "تمدن", "اردن", "معدن", "بولتن",
    "گلوتن", "خویشتن", "کرگدن", "نرمتن",
}
ROMAN_VERBS = {
    "kardan", "kardn", "shodan", "shudan", "budan", "boodan",
    "dadan", "gereftan", "dashtan", "mandan", "keshidan", "raftan", "amadan",
    "zadan", "goftan", "khordan", "neveshtan", "sakhtan", "pushidan", "pooshidan",
    "porsidan", "shekastan", "andakhtan", "gozashtan", "residan", "bordan",
}
def tokens(text: str):
    clean = "".join(c for c in unicodedata.normalize("NFC", text) if not unicodedata.combining(c))
    return re.findall(r"[\u0600-\u06ff]+|[a-z]+", clean.replace("ي","ی").replace("ك","ک").lower())

def suspects(raw: str) -> set[str]:
    result = set()
    for label, gloss in FIELD.findall(raw):
        if label.lower() == "persian":
            result.update(t for t in tokens(gloss) if ENDING.search(t) and t not in NOMINAL_ENDINGS)
        else:
            result.update(t for t in tokens(gloss) if t in ROMAN_VERBS)
    return result

def audit(database: Path):
    with sqlite3.connect("file:"+str(database)+"?mode=ro", uri=True) as conn:
        rows=conn.execute("SELECT entry_index,headword,raw FROM entries WHERE role IN ('noun','proper_noun') ORDER BY entry_index").fetchall()
    found=[]
    for idx, headword, raw in rows:
        flagged=suspects(raw)
        if flagged:
            found.append((idx,headword,", ".join(sorted(flagged))))
    print(f"Scanned {len(rows)} noun/proper-noun entries; {len(found)} candidate rows")
    for row in found:
        print(*row, sep=" | ")
    return found

if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--database", type=Path, default=DB)
    args=cli.parse_args()
    audit(args.database)
