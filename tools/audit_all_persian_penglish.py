#!/usr/bin/env python3
"""Resumable German -> Persian/Penglish lexical audit, local Qwen3.
All rows are checked; model decisions are proposals, not automatic DB edits.
Run: nice -n 10 ~/phd-venv/bin/python tools/audit_all_persian_penglish.py
"""
import argparse, csv, hashlib, json, os, re, sqlite3, sys, time
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
DB=Path.home()/"Dropbox/repo/data/nd_german_project/dictionary.sqlite3"
MODEL=Path.home()/"Dropbox/repo/data/nd_gen_ai_project/language/natural/large_model/Qwen3-4B-Q6_K.gguf"
STATE=Path.home()/".local/state/nd_german/translation_audit_20270101"
REPORT=STATE/"audit.sqlite3"
FA=re.compile(r"[\u0600-\u06ff]")
LATIN=re.compile(r"[A-Za-z]")
INF=re.compile(r"\b(?:کردن|شدن|بودن|داشتن|رفتن|آمدن|گرفتن|دادن|زدن|گفتن|ماندن|کشیدن|بردن|خواستن|خوردن|نوشتن|ساختن|خواندن|رسیدن|انداختن|گذاشتن)\b")
LABELS=("Persian","Penglish","Bedeutung","English","Grammatical role","Verwendung","Synonyme")
def field(raw,label):
    m=re.search(r"^"+re.escape(label)+r":[ \t]*([^\n]*)",raw,re.M|re.I)
    return m.group(1).strip() if m else ""
def sha(raw): return hashlib.sha256(raw.encode()).hexdigest()
def issues(role,fa,pg):
    out=[]
    if not FA.search(fa): out.append("missing_persian")
    if not LATIN.search(pg) or FA.search(pg): out.append("missing_or_nonlatin_penglish")
    if fa and pg and len(re.split(r"[;؛]",fa))!=len(re.split(r"[;؛]",pg)):out.append("sense_count_mismatch")
    if role in ("noun","proper_noun") and INF.search(fa):out.append("possible_noun_infinitive")
    if role=="verb" and not re.search(r"(?:دن|تن)(?=\s|$|[;؛،,.)])",fa):out.append("possible_verb_noninfinitive")
    if role=="unknown":out.append("unknown_role")
    return ",".join(out)
def snapshot(conn):
    if conn.execute("select count(*) from source").fetchone()[0]: return
    with sqlite3.connect("file:"+str(DB)+"?mode=ro",uri=True) as src:
        items=src.execute("select entry_index,headword,role,raw from entries order by entry_index").fetchall()
    vals=[]
    for i,word,role,raw in items:
        f={label:field(raw,label) for label in LABELS}
        vals.append((i,word,role,sha(raw),f["Persian"],f["Penglish"],f["Bedeutung"],f["English"],f["Grammatical role"],f["Verwendung"],f["Synonyme"],issues(role,f["Persian"],f["Penglish"])))
    conn.executemany("insert into source values(?,?,?,?,?,?,?,?,?,?,?,?)", vals)
    conn.commit()
    print("Snapshot:",len(items),"rows. Structural flags:",Counter(x for row in vals for x in row[-1].split(",") if x),flush=True)
def init():
    STATE.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(REPORT)
    conn.row_factory=sqlite3.Row
    conn.execute("pragma journal_mode=WAL")
    conn.executescript("""
      create table if not exists source(id integer primary key,word text,role text,hash text,fa text,pg text,definition text,en text,explicit_role text,usage text,synonyms text,flags text);
      create table if not exists result(id integer primary key,status text not null,fa_new text,pg_new text,reason text,raw_response text,elapsed real,checked_at text default current_timestamp);
    """)
    snapshot(conn)
    return conn

SYSTEM="""You are a bilingual German and Standard Iranian Persian lexicographer. Audit each dictionary record independently. The German lemma, actual grammatical category and German definition are primary; English gloss is only secondary and may itself be wrong. Check both Persian senses and the Latin Penglish: the latter must be natural Iranian romanization of the SAME Persian senses in the SAME order, not English or German. Nouns should be nominal, verbs Persian infinitives (e.g. raftan / رفتن, kardan / کردن), adjectives adjectives where possible. Do not remove valid senses. Do not use Dari. Keep correct entries intact; reject overly literal or semantically wrong translations. For each id output exactly one JSON object per line, no markdown. If correct: {"id":123,"s":"OK"}. If clearly wrong, provide concise corrected Persian and its exact Penglish transliteration: {"id":123,"s":"FIX","fa":"...; ...","pg":"...; ...","why":"short reason"}. If ambiguous, role/definition contradictory, or unsure: {"id":123,"s":"REVIEW","why":"short reason"}. Use semicolons separating senses in BOTH languages. Never change the German word or invent missing senses. Output every input id exactly once."""
def payload(rows):
    return [{"id":r["id"],"de":r["word"],"pos":r["role"],"role":r["explicit_role"],"definition":r["definition"][:900],"usage":r["usage"][:350],"synonyms":r["synonyms"][:350],"en":r["en"],"fa":r["fa"],"pg":r["pg"],"flags":r["flags"]} for r in rows]
def parse_reply(answer,rows):
    actual={}
    for x in re.findall(r"\{[^{}]*\}",answer):
        try:a=json.loads(x)
        except (ValueError,TypeError):continue
        i=a.get("id")
        if type(i)!=int or i in actual or a.get("s") not in {"OK","FIX","REVIEW"}:continue
        for k in ("fa","pg","why"):
            if not isinstance(a.get(k,""),str):a[k]=""
        if a["s"]=="FIX":
            if not FA.search(a.get("fa","")) or not LATIN.search(a.get("pg","")) or FA.search(a.get("pg","")) or len(re.split("[;؛]",a["fa"]))!=len(re.split("[;؛]",a["pg"])) or any("\n" in a.get(k,"") for k in ("fa","pg")):
                a["s"]="REVIEW";a["why"]="Invalid or unaligned model suggestion: "+a.get("why","")
        actual[i]=a
    return {r["id"]:actual[r["id"]] for r in rows if r["id"] in actual}
def export(conn):
    tmp=STATE/"results.tsv.tmp"
    with tmp.open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f,delimiter="\t")
        w.writerow(["id","german","role","old_persian","old_penglish","new_persian","new_penglish","status","reason","flags","original_sha256"])
        w.writerows(conn.execute("select s.id,s.word,s.role,s.fa,s.pg,r.fa_new,r.pg_new,r.status,r.reason,s.flags,s.hash from source s join result r using(id) order by s.id"))
    os.replace(tmp,STATE/"results.tsv")
    total=conn.execute("select count(*) from source").fetchone()[0]
    counts=dict(conn.execute("select status,count(*) from result group by status"))
    done=sum(counts.values())
    data={"total":total,"processed":done,"remaining":total-done,"status_counts":counts,"updated":time.strftime("%Y-%m-%d %H:%M:%S"),"note":"Local model results are unverified proposals; MODEL_ERROR is not a semantic review."}
    p=STATE/"progress.json.tmp";p.write_text(json.dumps(data,ensure_ascii=False,indent=2));os.replace(p,STATE/"progress.json")
    print(json.dumps(data),flush=True)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--batch",type=int,default=10)
    parser.add_argument("--threads",type=int,default=6)
    parser.add_argument("--limit",type=int,default=0,help="stop after N new rows")
    parser.add_argument("--report-only",action="store_true")
    parser.add_argument("--test-only",action="store_true",help="test selected known difficult cases without recording model results")
    args=parser.parse_args()
    conn=init()
    export(conn)
    if args.report_only:return
    from llama_cpp import Llama
    llm=Llama(model_path=str(MODEL),n_ctx=8192,n_threads=args.threads,n_threads_batch=args.threads,n_batch=256,verbose=False)
    def infer(rows,attempt=0):
        prompt="<|im_start|>system\n"+SYSTEM+"<|im_end|>\n<|im_start|>user\nAudit the following records. /no_think\n"+json.dumps(payload(rows),ensure_ascii=False,separators=(",",":"))+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        begin=time.monotonic()
        resp=llm.create_completion(prompt,max_tokens=min(1800,180*len(rows)+128),temperature=0,stop=["<|im_end|>","<|endoftext|>"])["choices"][0]["text"]
        elapsed=time.monotonic()-begin
        parsed=parse_reply(resp,rows)
        output=[]
        missing=[]
        for r in rows:
            a=parsed.get(r["id"])
            if a is None: missing.append(r);continue
            output.append((r["id"],a["s"],a.get("fa",""),a.get("pg",""),a.get("why",""),resp,elapsed))
        if missing:
            if attempt<2:
                for start in range(0,len(missing),max(1,len(missing)//2)):
                    output.extend(infer(missing[start:start+max(1,len(missing)//2)],attempt+1))
            else:
                output.extend((r["id"],"MODEL_ERROR","","","Could not get valid response after retries",resp,elapsed) for r in missing)
        return output
    if args.test_only:
        rows=conn.execute("select * from source where word in ('das Anliegen','langjährig','der Pitbull','schlüpfrig','der Bewährungshelfer','die Instanz','molekular','die Angst')").fetchall()
        for row in infer(rows): print(row[:5],flush=True)
        return
    processed=0;last=0
    while True:
        limit=args.batch if not args.limit else min(args.batch,args.limit-processed)
        if limit<=0:break
        # Review flagged rows first, but finish every unreviewed row.
        rows=conn.execute("select * from source where id not in (select id from result) order by (flags!='') desc,id limit ?",(limit,)).fetchall()
        if not rows:break
        result=infer(rows)
        conn.executemany("insert or replace into result(id,status,fa_new,pg_new,reason,raw_response,elapsed) values(?,?,?,?,?,?,?)",result);conn.commit()
        processed+=len(result)
        print("Batch",processed,[(r[0],r[1]) for r in result],flush=True)
        if processed-last>=50 or processed==len(result):
            export(conn);last=processed
    export(conn)
if __name__=="__main__":main()
