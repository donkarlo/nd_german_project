#!/usr/bin/env python3
"""Offline full-database semantic screening using NLLB translations.
Checks every Persian sense in both English and German. Reports suspect senses,
uses German headword/definition/role and Penglish alignment from the snapshot.
Never modifies dictionary.sqlite3 or declares machine results verified.
"""
import argparse, csv, difflib, json, os, re, sqlite3, sys, time, unicodedata
from pathlib import Path
from collections import Counter
import audit_all_persian_penglish as audit
MODEL=Path.home()/"Dropbox/repo/data/nd_gen_ai_project/language/natural/large_model/nllb-200-distilled-600M-ct2-int8"
def words(t):
    t=unicodedata.normalize("NFKD",t.casefold()).replace("ß","ss")
    t="".join(c for c in t if not unicodedata.combining(c))
    return [w for w in re.findall(r"[^\W\d_]+",t) if w not in {"a","an","the","to","of","for","in","and","is","be","it","its","der","die","das","ein","eine","einer","eines","einem","einen","den","dem","zu","von","und","im","in","mit","auf","sich","ist","werden","sein","etwas","jemand","jemanden","jemandem"}]
def pair(a,b):
    if not a or not b:return 0
    if a==b:return 1
    if min(len(a),len(b))>=4 and (a.startswith(b) or b.startswith(a)):return .85
    return difflib.SequenceMatcher(None,a,b).ratio()
def sim(a,b):
    a,b=words(a),words(b)
    if not a or not b:return 0
    # Match each content token against evidence without giving generic shared
    # words excessive weight.
    return sum(max(pair(x,y) for y in b) for x in a)/len(a)
def senses(s):
    return [v.strip() for v in re.split("[;؛]",s) if v.strip()] or [s]
def load():
    sys.path.insert(0,str(MODEL/"runtime"))
    import ctranslate2,sentencepiece
    sp=sentencepiece.SentencePieceProcessor(model_file=str(MODEL/"sentencepiece.bpe.model"))
    return ctranslate2,sp
def main():
    args=argparse.ArgumentParser()
    args.add_argument("--batch",type=int,default=48)
    args.add_argument("--threads",type=int,default=4)
    args.add_argument("--limit",type=int,default=0)
    args.add_argument("--report-only",action="store_true")
    v=args.parse_args()
    con=audit.init()
    con.execute("""create table if not exists backtranslation(id integer primary key,
          fa_to_en text,fa_to_de text,de_to_en text,min_score real,mean_score real,
          status text,reason text,checked_at text default current_timestamp)""")
    con.commit()
    def report():
        total=con.execute("select count(*) from source").fetchone()[0]
        counts=dict(con.execute("select status,count(*) from backtranslation group by status"))
        n=sum(counts.values())
        manual=con.execute("select count(*) from result where status='MANUAL_FIX'").fetchone()[0]
        data={"rows_total":total,"backtranslations_complete":n,"remaining":total-n,"status_counts":counts,"manual_fixes_applied":manual,"updated":time.strftime("%Y-%m-%d %H:%M:%S"),"warning":"This screens all entries; automatic matches are not verified lexical correctness. Suspicious and model-error rows need review."}
        tmp=audit.STATE/"backtranslation_progress.json.tmp"
        tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));os.replace(tmp,audit.STATE/"backtranslation_progress.json")
        tmp=audit.STATE/"backtranslation.tsv.tmp"
        with tmp.open("w",encoding="utf-8",newline="") as out:
            w=csv.writer(out,delimiter="\t")
            w.writerow(["id","german","role","definition","english","original_persian","original_penglish","back_to_en","back_to_de","independent_de_to_en","lowest_score","average_score","status","reason","structural_role_flags","source_hash"])
            w.writerows(con.execute("select s.id,s.word,s.role,s.definition,s.en,s.fa,s.pg,b.fa_to_en,b.fa_to_de,b.de_to_en,b.min_score,b.mean_score,b.status,b.reason,s.flags,s.hash from source s join backtranslation b using(id) order by case b.status when 'SUSPECT' then 0 when 'MODEL_ERROR' then 1 when 'MANUAL_FIX' then 2 else 3 end,b.min_score,s.id"))
        os.replace(tmp,audit.STATE/"backtranslation.tsv")
        print(json.dumps(data),flush=True)
    report()
    if v.report_only:return
    ct2,sp=load()
    tr=ct2.Translator(str(MODEL),device="cpu",compute_type="int8",intra_threads=v.threads,inter_threads=1)
    def translate(values,src,dst):
        seqs=[[src]+sp.encode(x[:400],out_type=str)+["</s>"] for x in values]
        out=tr.translate_batch(seqs,target_prefix=[[dst]]*len(seqs),beam_size=1,max_decoding_length=64,max_batch_size=64)
        return [sp.decode(r.hypotheses[0][1:]) for r in out]
    processed=0;last=0
    while True:
        batch=v.batch if not v.limit else min(v.batch,v.limit-processed)
        if batch<=0:break
        rows=con.execute("select s.*,r.status manual_status,r.fa_new,r.pg_new from source s left join result r using(id) where s.id not in(select id from backtranslation) order by (s.flags!='') desc,s.id limit ?",(batch,)).fetchall()
        if not rows:break
        try:
            fa=[];ranges=[]
            for row in rows:
                start=len(fa);fa.extend(senses(row["fa_new"] if row["manual_status"]=="MANUAL_FIX" else row["fa"]));ranges.append((start,len(fa)))
            en=translate(fa,"pes_Arab","eng_Latn")
            de=translate(fa,"pes_Arab","deu_Latn")
            ref=translate([r["word"] for r in rows],"deu_Latn","eng_Latn")
            output=[]
            for j,(r,(start,end)) in enumerate(zip(rows,ranges)):
                # Evaluate each sense separately. Match against both German and
                # independently translated German lemma, not just stored English.
                english_refs=senses(r["en"])+[ref[j]]
                german_refs=[r["word"],r["synonyms"],r["definition"],r["usage"]]
                scores=[]
                for ek,dk in zip(en[start:end],de[start:end]):
                    en_score=max(sim(ek,x) for x in english_refs)
                    de_score=max(sim(dk,x) for x in german_refs)
                    scores.append(max(en_score,de_score))
                low=min(scores) if scores else 0
                avg=sum(scores)/len(scores) if scores else 0
                reasons=[]
                if low<.57:reasons.append("At least one backtranslated sense has weak lexical agreement")
                if r["flags"]:reasons.append(r["flags"])
                status="SUSPECT" if reasons else "NO_LOW_MATCH"
                if r["manual_status"]=="MANUAL_FIX":status="MANUAL_FIX";reasons=["Directly human-reviewed correction already applied"]
                output.append((r["id"],"; ".join(en[start:end]),"; ".join(de[start:end]),ref[j],low,avg,status,"; ".join(reasons)))
            con.executemany("insert into backtranslation(id,fa_to_en,fa_to_de,de_to_en,min_score,mean_score,status,reason) values(?,?,?,?,?,?,?,?)",output)
            con.commit()
        except Exception as exc:
            print("Batch failed; no rows marked reviewed:",exc,flush=True)
            raise
        processed+=len(rows)
        print("Batch completed:",processed,"new rows",flush=True)
        if processed-last>=192 or processed==len(rows):report();last=processed
    report()
if __name__=="__main__":main()
