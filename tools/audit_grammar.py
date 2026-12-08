#!/usr/bin/env python3
"""Compare dictionary principal parts with the shared grammar engine without overwriting either."""
from pathlib import Path
import collections, csv, re, sqlite3, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'/'nd_german'))
from conjugation_core import GermanConjugator, IrregularVerbDatabase
p=Path(sys.argv[1])
g=GermanConjugator(IrregularVerbDatabase.from_sqlite(p))
c=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)
counts=collections.Counter()
with open(sys.argv[2],'w',encoding='utf-8',newline='') as out:
    writer=csv.writer(out,delimiter='\t')
    writer.writerow(['word','dictionary_present','dictionary_past','dictionary_perfect','engine_present','engine_past','engine_perfect','source'])
    for word,raw in c.execute("select headword,raw from entries where role='verb'"):
        if not re.fullmatch('[a-zäöüß]+',word): continue
        fields=dict(line.split(':',1) for line in raw.splitlines() if ':' in line)
        keys=['Präsens','Präteritum','Perfekt']
        vals=[fields.get(k,'').strip() for k in keys]
        if not all(re.fullmatch(r'ich [a-zäöüß]+(?: [a-zäöüß]+)?',x) for x in vals): continue
        try: r=g.conjugate(word)
        except ValueError: continue
        forms=dict(r.sections['INDIKATIV']); actual=[forms[k][0] for k in keys]
        counts['compared']+=1
        if actual!=vals:
            counts['differences']+=1
            if actual[2]!=vals[2]: counts['perfect differences']+=1
            writer.writerow([word,*vals,*actual,r.source])
print(dict(counts))
