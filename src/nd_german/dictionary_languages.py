"""Language-specific search and result presentation shared by desktop UI."""
import re
from functools import lru_cache
from dictionary_core import normalize_text

LANGUAGES = ("german", "english", "persian", "penglish")

# A common two-letter query touches almost all 17k entries. Keep a full
# working set. Raw text in the key invalidates edited translations.
@lru_cache(maxsize=24576)
def fields(raw, headword, lexeme, translation):
    values = {}
    for line in raw.splitlines()[1:]:
        label, sep, value = line.partition(":")
        if sep:
            values.setdefault(label.strip().casefold(), value.strip())
    result = {}
    for lang in LANGUAGES:
        if lang == "german":
            result[lang] = ((normalize_text(headword), normalize_text(lexeme)),
                            normalize_text(values.get("bedeutung", "")),
                            tuple(normalize_text(v) for v in re.split(r"[;؛,،]", values.get("wortfamilie", "")) if v.strip()))
        else:
            value = values.get(lang, translation if lang == "english" else "")
            result[lang] = (tuple(dict.fromkeys(normalize_text(v) for v in
                            [value, *re.split(r"[;؛,،]", value)] if v.strip())), "")
    return result

def rank(entry, query, languages):
    data = fields(entry.raw, entry.headword, entry.lexeme_norm, entry.translation)
    scores = []
    for lang in languages:
        q = query
        if lang == "english" and entry.role == "verb" and q.startswith("to "):
            q = q[3:]
        for value in data[lang][0]:
            if lang == "english" and entry.role == "verb" and value.startswith("to "):
                value = value[3:]
            if not q or not value:
                continue
            if value == q: priority = 0
            elif value.startswith(q): priority = 2
            elif (" " + q + " ") in (" " + value + " "): priority = 3
            elif q in value: priority = 4
            else: continue
            scores.append((priority, len(value)))
        if lang == "german" and q in data[lang][2]:
            scores.append((1, len(normalize_text(entry.lexeme_norm))))
        definition = data[lang][1]
        if q and definition and q in definition:
            scores.append((5, len(definition)))
    return min(scores, default=None)

def visible_detail(line, languages):
    label = line.partition(":")[0].strip().casefold()
    if label in ("bedeutung", "definition", "german", "synonyme", "antonyme", "verwendung", "gebrauch", "kollokation", "wortfamilie") and "german" not in languages:
        return ""
    if label == "ex":
        value = line.partition(":")[2].strip()
        de, sep, en = value.rpartition(": ")
        if "german" in languages and "english" in languages:
            return line
        if "german" in languages:
            return "ex: " + (de if sep else value)
        if "english" in languages and sep:
            return "ex: " + en
        return ""
    return line

def search_cached(index, query, languages, limit, cancelled=None):
    """Match the live SQLite database without rebuilding the entire in-memory index."""
    from types import SimpleNamespace
    import sqlite3
    import dictionary_core
    import dictionary_storage as storage
    if not languages:
        return []
    compact_query = query.replace(" ", "")
    if compact_query and len(compact_query) < 2:
        # A one-character substring matches nearly every row in search_norm;
        # wait for one more character instead of ranking the whole dictionary.
        return []

    def sorted_matches(candidates):
        found = []
        for candidate in candidates:
            if cancelled is not None and cancelled():
                return []
            score = rank(candidate, query, languages)
            if score is not None:
                found.append((score[0], 0 if query.startswith("to ") and candidate.role == "verb" else 1,
                              score[1], candidate.headword_norm, candidate))
        found.sort(key=lambda item: item[:4])
        return [item[4] for item in found[:limit]]
    try:
        storage._require_paths()
    except RuntimeError:
        if not query:
            return index.entries[:limit]
        if languages == {"german"} and len(compact_query) < 3:
            return []
        return sorted_matches(index.entries)

    if query and languages == {"german"} and len(compact_query) < 3:
        # Use the indexed German headword columns for short prefixes. A broad
        # substring scan here otherwise pulls almost the entire dictionary.
        upper = query + chr(0x10FFFF)
        try:
            with storage._connection() as conn:
                rows = conn.execute(
                    "SELECT entry_index FROM entries "
                    "WHERE (headword_norm >= ? AND headword_norm < ?) "
                    "OR (lexeme_norm >= ? AND lexeme_norm < ?) "
                    "ORDER BY CASE WHEN headword_norm = ? OR lexeme_norm = ? "
                    "THEN 0 ELSE 1 END, entry_index LIMIT 400",
                    (query, upper, query, upper, query, query),
                )
                ids = [row[0] for row in rows]
            live = storage._sync_live_candidate_entries(index, ids)
            return sorted_matches(live[i] for i in ids if i in live)
        except sqlite3.Error:
            return []

    try:
        with storage._connection() as conn:
            if not query:
                ids = [row[0] for row in conn.execute(
                    "SELECT entry_index FROM entries ORDER BY entry_index LIMIT ?", (limit,))]
            else:
                q = query[3:] if "english" in languages and query.startswith("to ") else query
                rows = conn.execute(
                    "SELECT entry_index,raw,headword,lexeme_norm,translation,role,headword_norm "
                    "FROM entries WHERE search_norm LIKE ? OR lexeme_norm LIKE ?", ("%"+q+"%", "%"+q+"%"))
                candidates = (SimpleNamespace(index=i, raw=raw, headword=h, lexeme_norm=lex,
                    translation=tr, role=role, headword_norm=hn)
                    for i,raw,h,lex,tr,role,hn in rows)
                ids = [e.index for e in sorted_matches(candidates)]
                if cancelled is not None and cancelled():
                    return []
                if not ids and "german" in languages and len(query)>=3:
                    rows = conn.execute(
                        "SELECT entry_index,lexeme_norm,headword_norm FROM entries "
                        "WHERE length(lexeme_norm) BETWEEN ? AND ?", (max(1,len(query)-3),len(query)+3))
                    scored = [(max(dictionary_core._similarity(query,lex),dictionary_core._similarity(query,h)),i)
                              for i,lex,h in rows]
                    scored.sort(key=lambda x:(-x[0],x[1]))
                    ids = [i for score,i in scored if score>=82][:limit]
        live = storage._sync_live_candidate_entries(index, ids)
        return [live[i] for i in ids if i in live]
    except (sqlite3.Error, OSError):
        # Dropbox may briefly replace the database. The cache uses identical ranking.
        return sorted_matches(index.entries) if query else index.entries[:limit]
