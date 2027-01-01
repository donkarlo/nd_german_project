import unittest
import verb_valency as v

class VerbRektionTests(unittest.TestCase):
    def test_no_invented_grammar(self):
        first = "marschieren (intransitiv): march"
        raw = first + "\nBedeutung: zu Fuß gehen."
        patterns = v._patterns_for_entry(raw, first, "marschieren")
        self.assertEqual(patterns, [])
        self.assertEqual(v._canonical_rektion_raw(raw, patterns), raw)

    def test_two_distinct_patterns(self):
        first = "wünschen: wish"
        raw = first + "\nRektion: jemandem [Dat.] + etwas [Akk.]\nRektion 2: sich [Dat.] + etwas [Akk.]"
        patterns = v._patterns_for_entry(raw, first, "wünschen")
        self.assertEqual(len(patterns), 2)
        self.assertEqual(patterns[0].display, "jemandem [Dat.] + etwas [Akk.]")

    def test_sense_label_and_infinitive(self):
        self.assertIsNotNone(v.REKTION_LINE_RE.fullmatch("Rektion [nach]: sich [Akk.] + nach etwas [Dat.]"))
        p = v._parse_pattern_text("Infinitiv ohne zu", first_line="wollen: want", headword="wollen")
        self.assertEqual(p.display, "Infinitiv ohne zu")

if __name__ == "__main__":
    unittest.main()

class NonVerbRektionTests(unittest.TestCase):
    def test_preposition_governs_alternative_cases(self):
        raw = "auf (Präposition): on\nRektion [Ort]: [Dat.]\nRektion 2 [Richtung]: [Akk.]"
        first = raw.splitlines()[0]
        self.assertTrue(v._has_rektion("preposition", "auf", raw, first))
        patterns = v._patterns_for_role(raw, first, "auf", "preposition")
        self.assertEqual([(p.sense_label,p.arguments[0].case_code) for p in patterns], [("Ort","DAT"),("Richtung","AKK")])
        self.assertTrue(all(p.arguments[0].role == "complement" for p in patterns))

    def test_nominal_and_adjectival_government(self):
        for role,head,prep,case in [("noun","das Interesse","an","DAT"),("adjective","stolz","auf","AKK")]:
            raw = head + "\nRektion: " + prep + (" jemandem/etwas [Dat.]" if case=="DAT" else " jemanden/etwas [Akk.]")
            p = v._patterns_for_role(raw,head,head,role)[0]
            self.assertEqual((p.arguments[0].preposition,p.arguments[0].case_code),(prep,case))

    def test_no_invented_nonverb_government(self):
        raw = "der Tisch: table\nBedeutung: Möbelstück."
        self.assertFalse(v._has_rektion("noun","der Tisch",raw,"der Tisch"))
        self.assertEqual(v._patterns_for_role(raw,"der Tisch","der Tisch","noun"),[])
