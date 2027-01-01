import importlib.util
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "tools/audit_noun_infinitives.py"
spec = importlib.util.spec_from_file_location("noun_audit", p)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

def test_flags_infinitive_and_old_penglish():
    assert audit.suspects("Persian: انتظار کشیدن; منتظر ماندن\nPenglish: entezar keshidan") == {"کشیدن", "ماندن", "keshidan"}
    assert audit.suspects("Persian: انتظار\nPenglish: entezar keshidan") == {"keshidan"}

def test_nominal_gloss_and_legitimate_suffixes_are_not_flagged():
    assert not audit.suspects("Persian: انتظار; نگارش; گردن‌بند; تمدن; معدن; بدن\nPenglish: entezar; negaresh")
    assert not audit.suspects("Persian: فراخوان; خوانش; خویشتن‌داری; کرگدن")

def test_detects_infinitive_in_multiword_gloss():
    assert "کردن" in audit.suspects("Persian: تمیز‌کردن شیشه\nPenglish: tamiz kardan shishe")


def test_current_dictionary_nouns_have_no_unreviewed_infinitives():
    import pytest
    if not audit.DB.is_file():
        pytest.skip("Authoritative dictionary is not available on this machine")
    assert not audit.audit(audit.DB), "Review each flagged noun gloss; never strip Persian infinitive suffixes automatically"
