from pathlib import Path
import sqlite3,sys,re,datetime,collections
ROOT=Path.home()/'Dropbox/repo/nd_german_project'
DB=ROOT.parent/'data/nd_german_project/dictionary.sqlite3'
sys.path.insert(0,str(ROOT/'src/nd_german'))
import dictionary_core as dc
import verb_valency as vv
from entry_valency_editor import install
install(vv)
PREP={}
def pre(words,case,label=None):
    for w in words.split('|'):
        PREP.setdefault(w.casefold(),[]).append((label,'['+case+'.]'))
pre('ab|aus|bei|mit|mitsamt|nach|seit|von|vom|zu|zum|zur|gegenüber|gemäß|entgegen|außer|an ... vorbei|bis hin zu|im Vergleich zu|zuliebe|am|im|samt','Dat')
pre('durch|für|gegen|ohne|um|wider|sonder|rund um|quer über|bis|via','Akk')
pre('bezüglich|inklusive|namens|abzüglich|angesichts|anhand|anlässlich|anstatt|anstelle|aufgrund|außerhalb|diesseits|eingedenk|einschließlich|hinsichtlich|infolge|inmitten|innerhalb|mithilfe|mittels|oberhalb|seitens|statt|trotz|um … willen|ungeachtet|unterhalb|unweit|voller|während|zugunsten|zuzüglich|zwecks','Gen')
for w in 'an auf hinter in neben über unter vor zwischen'.split():
    pre(w,'Dat','Ort/Lage (lokal)')
    pre(w,'Akk','Richtung/Ziel (lokal)')
pre('entlang','Akk','nachgestellt')
pre('entlang','Gen','vorangestellt')
pre('entlang','Dat','vorangestellt, seltener')
pre('zufolge','Dat','nachgestellt')
pre('zufolge','Gen','vorangestellt, seltener')
pre('wegen','Gen','Standardsprache')
pre('wegen','Dat','umgangssprachlich; auch in bestimmten standardsprachlichen Fällen')
pre('laut','Dat')
pre('laut','Gen')
pre('pro','Akk')
pre('pro','Dat')
pre('per','Akk')
pre('ab','Akk','Zeitpunkt, in bestimmten Wendungen')
pre('neben etwas sein / liegen','Dat')
pre('verbinden mit','Dat')
# Explicit fixed complements, grouped by the governed preposition and case.
ADJ={}
NOUN={}
def group(target,prep,case,words):
    for w in words.split('|'):
        ph={'Akk':'jemanden/etwas','Dat':'jemandem/etwas','Gen':'jemandes/einer Sache'}[case]
        target.setdefault(w.casefold(),[]).append((None,((prep+' ') if prep else '')+ph+' ['+case+'.]'))
def a(p,c,w):group(ADJ,p,c,w)
def n(p,c,w):group(NOUN,p,c,w)
a('an','Dat','interessiert|beteiligt|schuld|mitschuldig|reich|arm|erkrankt|orientiert|gelegen|gelegen sein|maßgeblich beteiligt')
a('an','Akk','gewöhnt|gebunden|angepasst')
a('auf','Akk','stolz|neidisch|eifersüchtig|gespannt|neugierig|wütend|sauer|böse|angewiesen|vorbereitet|eingestellt|gerichtet|bezogen|beschränkt|fixiert|konzentriert|spezialisiert|ausgerichtet|versessen|erpicht|aufgebracht')
a('aus','Dat','gemacht|gefertigt|gebildet')
a('bei','Dat','beliebt|bekannt|angesehen|verpönt')
a('für','Akk','belanglos|verantwortlich|zuständig|geeignet|ungeeignet|bereit|offen|dankbar|empfänglich|anfällig|bekannt|berühmt|typisch|charakteristisch|wichtig|unwichtig|notwendig|erforderlich|unerlässlich|nützlich|schädlich|gefährlich|sinnvoll|entscheidend|repräsentativ|ausschlaggebend|maßgeblich|bestimmt|verfügbar|verständlich|unverständlich|akzeptabel|unverzichtbar|unersetzlich|relevant|irrelevant|sensibel')
a('gegen','Akk','allergisch|immun|resistent|empfindlich|robust|gewappnet|versichert')
a('gegenüber','Dat','freundlich|höflich|misstrauisch|skeptisch|kritisch|aufgeschlossen|loyal|gleichgültig|verantwortlich|verpflichtet|distanziert|voreingenommen|tolerant|fair')
a('in','Dat','erfahren|bewandert|versiert|geübt|geschickt|ungeübt|tätig|erfolgreich')
a('in','Akk','verliebt|vernarrt|vertieft|verwickelt|verstrickt')
a('mit','Dat','zufrieden|unzufrieden|einverstanden|vertraut|bekannt|verwandt|befreundet|verheiratet|verlobt|verbunden|vergleichbar|identisch|vereinbar|unvereinbar|beschäftigt|überfordert|unterfordert|ausgestattet|versehen|bedeckt|gefüllt|beladen|kompatibel|inkompatibel|solidarisch|konfrontiert')
a('nach','Dat','süchtig|begierig|hungrig|durstig|verrückt')
a('über','Akk','froh|glücklich|unglücklich|erfreut|erstaunt|überrascht|entsetzt|erschrocken|empört|verärgert|wütend|traurig|betrübt|bestürzt|enttäuscht|beunruhigt|besorgt|informiert|unterrichtet|aufgebracht|fassungslos|verblüfft|erschüttert|erbost')
a('um','Akk','besorgt|bemüht|verlegen')
a('von','Dat','abhängig|unabhängig|überzeugt|begeistert|enttäuscht|erschöpft|befreit|betroffen|beeindruckt|fasziniert|umgeben|getrennt|unterscheidbar|verschieden|fern|frei|besessen|entfernt|abgeleitet')
a('vor','Dat','sicher|geschützt|gefeit|ängstlich')
a('zu','Dat','bereit|fähig|unfähig|entschlossen|verpflichtet|berechtigt|geneigt|geeignet|gezwungen|komplementär|parallel|senkrecht|proportional|analog|freundlich|höflich|nett|gemein|gut|lieb|streng|loyal')
a('','Dat','ähnlich|gleich|überlegen|unterlegen|ebenbürtig|gewachsen|zugetan|abgeneigt|zugeneigt|dankbar|behilflich|dienlich|treu|untreu|bekannt|fremd|nah|nahe|fern|gerecht|recht|willkommen|zumutbar|unzumutbar|angemessen|entsprechend|zugänglich|unzugänglich|schuldig|verpflichtet|verbunden|verwandt')
a('','Gen','bewusst|gewiss|sicher|würdig|unwürdig|überdrüssig|satt|verlustig|kundig|mächtig|bedürftig|verdächtig|teilhaftig')
a('','Akk','wert|leid|los|gewohnt')
n('an','Dat','Interesse|Anteil|Anteilnahme|Teilnahme|Beteiligung|Mangel|Bedarf|Übermaß|Freude|Spaß|Lust|Gefallen|Zweifel|Kritik|Erkrankung|Leiden|Schuld|Mitschuld|Änderung|Verbesserung|Arbeit|Verlust|Gewinn|Zuwachs|Reichtum|Armut')
n('an','Akk','Erinnerung|Gedanke|Frage|Bitte|Appell|Antrag|Anpassung|Gewöhnung|Bindung|Anschluss|Anknüpfung|Anforderung|Anspruch|Erwartung|Forderung|Übergabe|Übermittlung|Lieferung|Mitteilung|Nachricht|Verweis|Hinweis')
n('auf','Akk','Hoffnung|Aussicht|Anspruch|Recht|Anrecht|Antwort|Reaktion|Reagieren|Vorbereitung|Hinweis|Verweis|Bezug|Rücksicht|Rache|Neid|Eifersucht|Stolz|Freude|Lust|Appetit|Durst|Wut|Einfluss|Auswirkung|Wirkung|Ausblick|Anspielung|Beschränkung|Konzentration|Spezialisierung|Verzicht|Zugriff|Zugang|Angriff|Anschlag|Blick|Sicht|Verdacht|Rückblick|Vorschau|Rabatt|Warten|Einstellung|Ausrichtung|Anpassung')
n('aus','Dat','Flucht|Austritt|Ausreise|Auszug|Entlassung|Rückkehr|Herkunft')
n('bei','Dat','Hilfe|Unterstützung|Assistenz|Mithilfe')
n('für','Akk','Verantwortung|Zuständigkeit|Eignung|Bereitschaft|Begeisterung|Interesse|Leidenschaft|Vorliebe|Neigung|Verständnis|Verständnislosigkeit|Mitgefühl|Sympathie|Antipathie|Dank|Dankbarkeit|Entschuldigung|Begründung|Grund|Ursache|Erklärung|Beleg|Beweis|Beispiel|Voraussetzung|Bedingung|Möglichkeit|Gelegenheit|Chance|Preis|Entschädigung|Ersatz|Ausgleich|Entgelt|Belohnung|Strafe|Entscheidung|Argument|Werbung|Empfehlung|Stimme|Garantie|Bürgschaft|Schutz|Unterstützung|Hilfe|Förderung|Engagement|Verwendung|Anlass|Motivation|Respekt|Sorge|Vorsorge|Verständnis')
n('gegen','Akk','Kampf|Protest|Widerstand|Einwand|Widerspruch|Beschwerde|Klage|Anklage|Argument|Verstoß|Angriff|Schutz|Abwehr|Impfung|Immunität|Resistenz|Allergie|Vorurteil|Hass|Entscheidung|Verfahren|Maßnahme|Demonstration|Beweis|Verdacht')
n('gegenüber','Dat','Verhalten|Haltung|Einstellung|Verantwortung|Verpflichtung|Misstrauen|Skepsis|Vorbehalt|Toleranz|Respekt|Loyalität|Offenheit')
n('in','Dat','Erfahrung|Kenntnis|Kompetenz|Fortschritt|Erfolg|Übung|Tätigkeit')
n('in','Akk','Einblick|Einsicht|Eintritt|Einstieg|Einreise|Einzug|Investition|Eingriff|Integration|Vertrauen|Einführung|Umwandlung|Verwandlung')
n('mit','Dat','Kontakt|Verbindung|Zusammenhang|Zusammenarbeit|Kooperation|Partnerschaft|Beziehung|Verhältnis|Umgang|Auseinandersetzung|Gespräch|Diskussion|Debatte|Streit|Konflikt|Verhandlung|Treffen|Begegnung|Vergleich|Übereinstimmung|Vereinbarung|Vertrag|Erfahrung|Zufriedenheit|Unzufriedenheit|Einverständnis|Mitleid|Mitgefühl|Solidarität|Problem|Schwierigkeit|Geduld|Ungeduld|Versorgung|Ausstattung|Handel|Verkehr|Kommunikation')
n('nach','Dat','Suche|Frage|Nachfrage|Verlangen|Sehnsucht|Wunsch|Bedürfnis|Sucht|Hunger|Durst|Streben|Ruf|Forderung|Bitte|Drang|Gier')
n('über','Akk','Freude|Ärger|Wut|Trauer|Enttäuschung|Empörung|Überraschung|Verwunderung|Unmut|Besorgnis|Beschwerde|Klage|Diskussion|Debatte|Gespräch|Bericht|Information|Auskunft|Mitteilung|Nachricht|Urteil|Entscheidung|Abstimmung|Einigung|Übersicht|Überblick|Kontrolle|Herrschaft|Macht|Verfügung|Vortrag|Referat|Studie|Untersuchung')
n('um','Akk','Sorge|Angst|Furcht|Bemühung|Bemühen|Bitte|Bewerbung|Kampf|Wettbewerb|Konkurrenz|Streit|Trauer|Sorgen|Auseinandersetzung')
n('von','Dat','Abhängigkeit|Unabhängigkeit|Befreiung|Trennung|Abschied|Abstand|Entfernung|Abweichung|Unterscheidung|Unterschied|Ausschluss|Rücktritt|Befreiung|Abwesenheit|Überzeugung|Kenntnis|Vorstellung|Bericht|Erzählung|Kopie|Abbild|Erholung')
n('vor','Dat','Angst|Furcht|Respekt|Ehrfurcht|Scham|Scheu|Abscheu|Warnung|Schutz|Vorsicht|Flucht|Rettung|Sicherheit|Befreiung')
n('zu','Dat','Beziehung|Verhältnis|Kontakt|Verbindung|Zugang|Einladung|Aufforderung|Anleitung|Anregung|Bereitschaft|Fähigkeit|Unfähigkeit|Neigung|Entschluss|Entscheidung|Verpflichtung|Berechtigung|Erlaubnis|Genehmigung|Zustimmung|Beitrag|Schlüssel|Anlass|Gelegenheit|Möglichkeit|Alternative|Gegensatz|Unterschied|Ähnlichkeit|Übergang|Entwicklung|Weg|Schritt|Liebe|Vertrauen|Zuneigung|Anreiz|Motivation|Ermutigung|Hinweis|Verweis|Ergänzung|Kommentar|Stellungnahme|Information|Frage|Rat|Empfehlung|Vorschlag')
n('','Gen','Anbetracht')
def unique(items):return list(dict.fromkeys(items))
def nonverb_patterns(raw,first,head,role):
    return vv._patterns_for_role(raw,first,head,role)
def lines_with(raw,patterns):
    old=raw.splitlines()
    existing=[m.group('value').strip() for l in old if (m:=vv.REKTION_LINE_RE.match(l))]
    # Do not replace existing patterns; add only genuinely missing case/prep/sense patterns.
    if existing:
        if raw.startswith('mithilfe ') and existing == ['Genitiv; mithilfe von + Dativ']:
            return raw.replace('Rektion: Genitiv; mithilfe von + Dativ',
                               'Rektion: [Gen.]\nRektion 2 [mit von]: von jemandem/etwas [Dat.]')
        return raw
    labels=[]
    for i,(sense,value) in enumerate(unique(patterns),1):
        labels.append('Rektion'+(' '+str(i) if i>1 else '')+(' ['+sense+']' if sense else '')+': '+value)
    pos=next((i for i,l in enumerate(old) if l.lower().startswith('ex:')),len(old))
    return '\n'.join(old[:pos]+labels+old[pos:])
def main():
    con=sqlite3.connect(DB,timeout=20)
    con.execute('PRAGMA foreign_keys=ON')
    backup=Path.home()/'.local/share/nd_german/backups'/('dictionary.before_nonverb_rektion_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.sqlite3')
    backup.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(backup) as b: con.backup(b)
    print('backup',backup,flush=True)
    rows=con.execute('select entry_index,raw,first_line,headword,role,headword_norm from entries').fetchall()
    counts=collections.Counter(); skipped=[]; added=[]
    con.execute('BEGIN IMMEDIATE')
    try:
        # Distinguish the conjunction seit from its missing prepositional homograph.
        if not any(h.casefold()=='seit' and r=='preposition' for _,_,_,h,r,_ in rows):
            raw='seit [zaɪ̯t] (Präposition): since; for\nEnglish: since; for\nPersian: از (زمانی به بعد); به مدت\nPenglish: az (zamani be bad); be moddat\nBedeutung: bezeichnet den Beginn eines bis jetzt andauernden Zeitraums.\nex: Seit einem Jahr wohne ich hier.: I have lived here for a year.\nex: Seit dem Montag ist er krank.: He has been ill since Monday.'
            e=dc.parse_entry(raw)
            idx=con.execute('select coalesce(max(entry_index),-1)+1 from entries').fetchone()[0]
            assert e.role=='preposition'
            con.execute('insert into entries values(?,?,?,?,?,?,?,?,?,?)',(idx,e.raw,e.first_line,e.headword,e.role,e.translation,e.headword_norm,e.headword_norm,e.translation_norm,e.search_norm))
            rows.append((idx,e.raw,e.first_line,e.headword,e.role,e.headword_norm))
            added.append(e.headword)
        extra_preps = {
            'hinter': 'hinter [ˈhɪntɐ] (Präposition): behind\nEnglish: behind\nPersian: پشت\nPenglish: posht\nBedeutung: bezeichnet eine Lage auf der Rückseite oder eine Richtung dorthin.\nex: Das Auto steht hinter dem Haus.: The car is behind the house.\nex: Ich fahre hinter das Haus.: I drive behind the house.',
            'bezüglich': 'bezüglich [bəˈt͡syːklɪç] (Präposition): regarding\nEnglish: regarding; with respect to\nPersian: در مورد; در خصوص\nPenglish: dar morede; dar khosoose\nBedeutung: in Bezug auf etwas.\nex: Bezüglich des Termins habe ich eine Frage.: I have a question regarding the appointment.\nex: Bezüglich der Kosten gibt es keine Neuigkeiten.: There is no news regarding the costs.',
            'inklusive': 'inklusive [ɪnkluˈziːvə] (Präposition): including\nEnglish: including\nPersian: شاملِ; با احتساب\nPenglish: shamele; ba ehtesab\nBedeutung: einschließlich einer Sache oder Person.\nex: Der Preis ist inklusive aller Gebühren.: The price includes all fees.\nex: Das Angebot gilt inklusive des Frühstücks.: The offer includes breakfast.',
            'namens': 'namens [ˈnaːməns] (Präposition): on behalf of\nEnglish: on behalf of; in the name of\nPersian: به نمایندگی از; به نامِ\nPenglish: be namayandegi az; be name\nBedeutung: im Namen einer Person oder Institution.\nex: Namens des Vereins danke ich Ihnen.: I thank you on behalf of the association.\nex: Sie sprach namens ihrer Kollegen.: She spoke on behalf of her colleagues.',
        }
        for word,new_raw in extra_preps.items():
            if any(h.casefold()==word and r=='preposition' for _,_,_,h,r,_ in rows): continue
            e=dc.parse_entry(new_raw)
            idx=con.execute('select coalesce(max(entry_index),-1)+1 from entries').fetchone()[0]
            assert e.role=='preposition'
            con.execute('insert into entries values(?,?,?,?,?,?,?,?,?,?)',(idx,e.raw,e.first_line,e.headword,e.role,e.translation,e.headword_norm,e.headword_norm,e.translation_norm,e.search_norm))
            rows.append((idx,e.raw,e.first_line,e.headword,e.role,e.headword_norm))
            added.append(e.headword)
        for idx,raw,first,head,role,norm in rows:
            key=head.casefold()
            if role=='noun': key=re.sub(r'^(der|die|das|ein|eine)\s+','',key)
            patterns={'preposition':PREP,'adjective':ADJ,'noun':NOUN}.get(role,{}).get(key,[])
            if role=='preposition' and not patterns: skipped.append((head,raw.splitlines()[0]))
            if not patterns: continue
            new=lines_with(raw,patterns)
            if head=="via" and role=="preposition": new=new.replace("via Kontakten", "via persönliche Kontakte")
            if new!=raw:
                con.execute('update entries set raw=?,search_norm=? where entry_index=?',(new,dc.normalize_text(new),idx))
                counts[role]+=1
        # Reindex all explicit non-verbal entries without touching the existing verb data.
        for idx,raw,first,head,role,norm in con.execute("select entry_index,raw,first_line,headword,role,headword_norm from entries where role not in ('verb','phrase')").fetchall():
            if not vv._has_rektion(role,head,raw,first):continue
            pats=nonverb_patterns(raw,first,head,role)
            if pats:
                vv._replace_valency(con,entry_index=idx,headword=head,headword_norm=norm,role=role,patterns=pats)
        vv._refresh_fts(con)
        assert con.execute('pragma integrity_check').fetchone()[0]=='ok'
        assert not con.execute('pragma foreign_key_check').fetchall()
        con.commit()
    except:con.rollback();raise
    print('Updated:',dict(counts),'new:',added,'unmapped prepositions:',skipped)
    print('Structured roles:',con.execute("select dictionary_role,count(*) from verb_valency_entries group by dictionary_role").fetchall())
    print('Total:',con.execute('select count(*) from entries').fetchone())
    for r in con.execute("select e.headword,p.sense_label,p.display_text,g.label_de from verb_valency_entries e join verb_valency_patterns p using(entry_key) join verb_valency_arguments a using(pattern_id) join grammatical_cases g using(case_id) where e.headword in ('wegen','aufgrund','auf','seit','das Interesse','die Angst','interessiert','stolz') and e.dictionary_role!='verb' order by e.headword,p.pattern_order"):print(r)
if __name__=='__main__':main()
