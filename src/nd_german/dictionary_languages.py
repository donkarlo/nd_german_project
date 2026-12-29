"""Language-specific search and result presentation shared by desktop UI."""
import re
from bisect import bisect_left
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
    return _rank_prepared(entry, query, languages, fields(entry.raw, entry.headword, entry.lexeme_norm, entry.translation))

def _rank_prepared(entry, query, languages, data):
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
            elif (" " + q + " ") in (" " + value + " "): priority = 1
            elif value.startswith(q): priority = 3
            elif q in value: priority = 4
            else: continue
            scores.append((priority, len(value)))
        if lang == "german" and q in data[lang][2]:
            scores.append((2, len(normalize_text(entry.lexeme_norm))))
        definition = data[lang][1]
        if q and definition and q in definition:
            scores.append((5, len(definition)))
    return min(scores, default=None)

def result_sort_key(entry, score, query, languages):
    # A bare German headword precedes an article-stripped lemma, e.g.
    # leben before das Leben. All exact matches still precede similar words.
    exact_head = 2
    if "german" in languages and score[0] == 0:
        if entry.headword_norm == query:
            exact_head = 0
        elif entry.lexeme_norm == query:
            exact_head = 1
    return (score[0], exact_head,
            0 if query.startswith("to ") and entry.role == "verb" else 1,
            score[1], entry.headword_norm)


_REKTION_LABEL = re.compile(r"rektion(?:\s+(\d+))?(?:\s*\[[^\]]+\])?", re.I)


def detail_groups(lines):
    grammar, rektions, rest = [], [], []
    for line in lines:
        if not line:
            continue
        label = line.partition(":")[0].strip().casefold()
        match = _REKTION_LABEL.fullmatch(label)
        if match:
            rektions.append((int(match.group(1) or 1), line))
        elif label in {"plural", "genitiv", "komparativ", "superlativ"}:
            grammar.append(line)
        else:
            rest.append(line)
    grammar.extend(line for _, line in sorted(rektions, key=lambda item: item[0]))
    return grammar, rest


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

class LanguageSearchIndex:
    """Immutable lexical projection with prefix lookup and complete substring fallback.

    Only actual meanings, headwords, word families and German definitions are
    indexed. Examples and grammatical metadata cannot inflate the candidate set.
    No dictionary data or SQLite schema is changed.
    """
    def __init__(self, entries):
        self.entries = tuple(entries)
        self.data = []
        self.haystacks = []
        self.prefixes = {lang: [] for lang in LANGUAGES}
        self.tokens = {lang: {} for lang in LANGUAGES}
        for i, entry in enumerate(self.entries):
            data = fields(entry.raw, entry.headword, entry.lexeme_norm, entry.translation)
            self.data.append(data)
            haystack = {}
            for lang in LANGUAGES:
                values = list(data[lang][0])
                if lang == "german":
                    values += list(data[lang][2])
                if lang == "english" and entry.role == "verb":
                    values += [v[3:] for v in values if v.startswith("to ")]
                haystack[lang] = "\0".join((*values, data[lang][1]))
                self.prefixes[lang].extend((v, i) for v in set(values) if v)
                for token in {token for value in values for token in value.split()}:
                    self.tokens[lang].setdefault(token, set()).add(i)
            self.haystacks.append(haystack)
        for terms in self.prefixes.values():
            terms.sort()

    def search(self, query, languages, limit, cancelled=None):
        if not query or not languages or limit <= 0:
            return []
        def stopped():
            return cancelled is not None and cancelled()
        direct = set()
        for lang in languages:
            terms = self.prefixes[lang]
            queries = [query]
            if lang == "english" and query.startswith("to "):
                queries.append(query[3:])
            for q in queries:
                if q:
                    lo = bisect_left(terms, (q, -1))
                    hi = bisect_left(terms, (q + chr(0x10FFFF), -1))
                    direct.update(i for _, i in terms[lo:hi])
                    direct.update(self.tokens[lang].get(q, ()))

        found = []
        def consider(i):
            entry = self.entries[i]
            score = _rank_prepared(entry, query, languages, self.data[i])
            if score is not None:
                found.append((*result_sort_key(entry, score, query, languages), i))
        for i in direct:
            if stopped():
                return []
            consider(i)
        # The token and prefix indexes cover all strong single-word results.
        # Multiword queries can occur inside a longer phrase, so scan those too.
        if " " in query or sum(item[0] <= 3 for item in found) < limit:
            for i, haystack in enumerate(self.haystacks):
                if stopped():
                    return []
                if i in direct:
                    continue
                if any(query in haystack[lang] or
                       (lang == "english" and query.startswith("to ") and query[3:] in haystack[lang])
                       for lang in languages):
                    consider(i)
        found.sort()
        return [item[-1] for item in found[:limit]]


# Single immutable projection shared by sequential background search jobs.
# A cancelled UI task can leave it ready for the subsequent keystroke.
_prepared_signature = None
_prepared_index = None


def search_cached(index, query, languages, limit, cancelled=None):
    """Search the current SQLite snapshot without full raw-row scans per key."""
    import sqlite3
    import dictionary_core
    import dictionary_storage as storage
    global _prepared_signature, _prepared_index
    if not languages or limit <= 0:
        return []
    def stopped():
        return cancelled is not None and cancelled()
    signature = None
    try:
        storage._require_paths()
        signature = storage._refresh_live_index(index)
    except (RuntimeError, sqlite3.Error, OSError):
        # A concurrent Dropbox replacement can temporarily make SQLite
        # unavailable. Keep the last consistent in-memory snapshot searchable.
        pass

    if signature is not None:
        if signature != _prepared_signature or _prepared_index is None:
            _prepared_index = LanguageSearchIndex(index.entries)
            _prepared_signature = signature
        prepared = _prepared_index
    else:
        prepared = LanguageSearchIndex(index.entries)

    if stopped():
        return []
    if not query:
        return index.entries[:limit]
    if len(query.replace(" ", "")) < 2:
        return []
    ids = prepared.search(query, languages, limit, cancelled)
    if not ids and not stopped() and "german" in languages and len(query)>=3:
        scored = []
        for i, entry in enumerate(index.entries):
            if stopped():
                return []
            lex = entry.lexeme_norm
            if max(1,len(query)-3) <= len(lex) <= len(query)+3:
                score = max(dictionary_core._similarity(query,lex),
                            dictionary_core._similarity(query,entry.headword_norm))
                if score >= 82:
                    scored.append((-score,i))
        scored.sort()
        ids = [i for _,i in scored[:limit]]
    return [index.entries[i] for i in ids if 0 <= i < len(index.entries)]
