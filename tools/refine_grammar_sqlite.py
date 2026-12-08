#!/usr/bin/env python3
"""Curated lexical exceptions discovered in the dictionary comparison.
Do not import arbitrary dictionary conjugations: they include incorrect/ambiguous data.
"""
from pathlib import Path
import sys, sqlite3
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'/'nd_german'))
from conjugation_core import (IrregularVerbDatabase, GermanConjugator, VerbRecord,
    regular_present, regular_preterite, regular_konjunktiv_i, strong_preterite,
    konjunktiv_ii_from_first)
from grammar_storage import read_grammar

p=Path(sys.argv[1])
verbs, aux, _, _=read_grammar(p)
engine=GermanConjugator(IrregularVerbDatabase.from_sqlite(p))
records={}

def weak(word, part, auxiliary='haben', prefix='', base=None):
    base=base or word
    def pref(forms):
        return [f'{f} {prefix}' for f in forms] if prefix else list(forms)
    present=regular_present(base)
    past=regular_preterite(base)
    k1=regular_konjunktiv_i(base)
    if base.endswith(('eln','ern')):
        k1[3]=k1[5]=base
    imp=engine._regular_imperative_du(base)
    records[word]=dict(present=pref(present),preterite=pref(past),
        konjunktiv_i=pref(k1),konjunktiv_ii=pref(past),participle=part,auxiliary=auxiliary,
        imperative_du=pref([imp])[0],imperative_ihr=pref([present[4]])[0])

def compound(word, base, prefix, separable, part, auxiliary):
    data=records.get(base) or verbs.get(base)
    if data is None: raise ValueError(base)
    r=VerbRecord.from_mapping(base,data)
    def pref(forms):
        return [f'{f} {prefix}' if separable else prefix+f for f in forms]
    present=engine._record_present(r)
    records[word]=dict(present=pref(present),preterite=pref(engine._record_preterite(r)),
        konjunktiv_i=pref(engine._record_k1(r)),konjunktiv_ii=pref(engine._record_k2(r)),
        participle=part,auxiliary=auxiliary,
        imperative_du=pref([r.imperative_du or engine._regular_imperative_du(base)])[0],
        imperative_ihr=pref([r.imperative_ihr or present[4]])[0])

def strong(word, past, part, k2, imperative, auxiliary='haben'):
    records[word]=dict(preterite_ich=past,participle=part,auxiliary=auxiliary,
        konjunktiv_ii_ich=k2,imperative_du=imperative)

# False prefix splits, weak verbs resembling strong compounds and common
# inseparable / separable prefixes not handled by the heuristic.
for word,part,auxiliary in [
    ('herrschen','geherrscht','haben'),('hindern','gehindert','haben'),
    ('erben','geerbt','haben'),('begleiten','begleitet','haben'),
    ('bereiten','bereitet','haben'),('analysieren','analysiert','haben'),
    ('rahmen','gerahmt','haben'),('erwähnen','erwähnt','haben'),
    ('verwöhnen','verwöhnt','haben'),('überreagieren','überreagiert','haben'),
    ('unterschätzen','unterschätzt','haben'),('überschatten','überschattet','haben'),
    ('durchschauen','durchschaut','haben'),('verreisen','verreist','sein'),
    ('paddeln','gepaddelt','sein'),('radeln','geradelt','sein'),
    ('tauchen','getaucht','sein'),('segeln','gesegelt','sein'),
    ('verenden','verendet','sein')]:
    weak(word,part,auxiliary)
for word,base,prefix,part,auxiliary in [
    ('darstellen','stellen','dar','dargestellt','haben'),
    ('offenlegen','legen','offen','offengelegt','haben'),
    ('klarmachen','machen','klar','klargemacht','haben'),
    ('bereitstellen','stellen','bereit','bereitgestellt','haben'),
    ('ablehnen','lehnen','ab','abgelehnt','haben'),
    ('ausprobieren','probieren','aus','ausprobiert','haben'),
    ('anprobieren','probieren','an','anprobiert','haben'),
    ('aufbewahren','bewahren','auf','aufbewahrt','haben'),
    ('zubereiten','bereiten','zu','zubereitet','haben'),
    ('vorbereiten','bereiten','vor','vorbereitet','haben'),
    ('vorhersagen','sagen','vorher','vorhergesagt','haben'),
    ('hinzufügen','fügen','hinzu','hinzugefügt','haben'),
    ('auftauchen','tauchen','auf','aufgetaucht','sein'),
    ('abtauchen','tauchen','ab','abgetaucht','sein'),
    ('hinreisen','reisen','hin','hingereist','sein'),
    ('anhängen','hängen','an','angehängt','haben'),
    ('aufhängen','hängen','auf','aufgehängt','haben'),
]:
    weak(word,part,auxiliary,prefix,base)
for word,base,prefix,separable,part,auxiliary in [
    ('übertreiben','treiben','über',False,'übertrieben','haben'),
    ('überspringen','springen','über',False,'übersprungen','haben'),
    ('unterstreichen','streichen','unter',False,'unterstrichen','haben'),
    ('unterschreiben','schreiben','unter',False,'unterschrieben','haben'),
    ('überlassen','lassen','über',False,'überlassen','haben'),
    ('begehen','gehen','be',False,'begangen','haben'),
    ('betreten','treten','be',False,'betreten','haben'),
    ('vertreten','treten','ver',False,'vertreten','haben'),
    ('erfahren','fahren','er',False,'erfahren','haben'),
    ('erscheinen','scheinen','er',False,'erschienen','sein'),
    ('wahrnehmen','nehmen','wahr',True,'wahrgenommen','haben'),
    ('hervorheben','heben','hervor',True,'hervorgehoben','haben'),
    ('hochladen','laden','hoch',True,'hochgeladen','haben'),
    ('hochwerfen','werfen','hoch',True,'hochgeworfen','haben'),
    ('bekanntgeben','geben','bekannt',True,'bekanntgegeben','haben'),
    ('zusammenbrechen','brechen','zusammen',True,'zusammengebrochen','sein'),
    ('abbiegen','biegen','ab',True,'abgebogen','sein'),
    ('sichergehen','gehen','sicher',True,'sichergegangen','sein'),
    ('erkennen','kennen','er',False,'erkannt','haben'),
    ('anerkennen','erkennen','an',True,'anerkannt','haben'),
    ('vollziehen','ziehen','voll',False,'vollzogen','haben'),
    ('nachvollziehen','vollziehen','nach',True,'nachvollzogen','haben'),
]:
    compound(word,base,prefix,separable,part,auxiliary)
strong('verzeihen','verzieh','verziehen','verziehe','verzeih')
strong('betrügen','betrog','betrogen','betröge','betrüg')
# Existing base records remain untouched; new exact lexical forms take precedence.
with sqlite3.connect(p,timeout=15) as db:
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('BEGIN IMMEDIATE')
    inserted=0
    for word,record in records.items():
        VerbRecord.from_mapping(word,record)
        if word in verbs: continue
        db.execute('INSERT INTO grammar_verbs VALUES (?)',(word,))
        for key,value in record.items():
            rows=[(word,key,i,v) for i,v in enumerate(value)] if isinstance(value,list) else [(word,key,-1,value)]
            db.executemany('INSERT INTO grammar_verb_forms VALUES (?,?,?,?)',rows)
        inserted+=1
    notes = {
        'überspringen':'For the inseparable verb meaning to skip. The separable verb (e.g. a spark jumping across) has a different conjugation.',
        'tauchen':'Both haben and sein can occur, depending on meaning and context.',
        'paddeln':'Haben is also possible when describing an activity rather than movement.',
        'radeln':'Haben is also possible when describing an activity rather than movement.',
        'segeln':'Haben is also possible when describing an activity rather than movement.',
        'anhängen':'Weak forms shown for attaching something; other meanings may have different forms.',
    }
    for word, note in notes.items():
        db.execute("INSERT OR REPLACE INTO grammar_verb_forms VALUES (?,'note',-1,?)",(word,note))
    print('Curated exact lexical records added:',inserted)
