import com.nd_german.android.grammar.GermanGrammar;
import com.nd_german.android.grammar.GrammarData;
import java.util.*;
import com.nd_german.android.grammar.ConjugationResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.UncheckedIOException;

class GrammarRegression {
    private static void equal(String expected, String actual) {
        if (!expected.equals(actual))
            throw new AssertionError("Expected " + expected + ", got " + actual);
    }

    private static void verb(GermanGrammar grammar, String infinitive, String present,
                             String past, String participle, String perfect) {
        ConjugationResult result = grammar.conjugate(infinitive);
        var indicative = result.getSections().get("INDIKATIV");
        equal(present, indicative.get(0).getLines().get(0));
        equal(past, indicative.get(1).getLines().get(0));
        equal(participle, result.getParticiple());
        equal(perfect, indicative.get(3).getLines().get(0));
        if (result.getSource().contains(".yaml")) throw new AssertionError("Internal filename exposed");
    }

    public static void main(String[] args) {
        Map<String,Map<String,Object>> verbs = new LinkedHashMap<>();
        Map<String,String> auxiliaries = new LinkedHashMap<>();
        Map<String,Map<String,String>> nouns = new LinkedHashMap<>();
        Map<String,String> adjectives = new LinkedHashMap<>();
        try {
            for (String line : Files.readAllLines(Path.of(args[0]))) {
                String[] x = line.split("\\t", -1);
                String value = new String(Base64.getDecoder().decode(x[x.length-1]), java.nio.charset.StandardCharsets.UTF_8);
                switch(x[0]) {
                    case "v" -> {
                        Map<String,Object> record = verbs.computeIfAbsent(x[1], key -> new LinkedHashMap<>());
                        if (x[3].equals("-1")) record.put(x[2], value);
                        else ((List<String>)record.computeIfAbsent(x[2], key -> new ArrayList<String>())).add(value);
                    }
                    case "a" -> auxiliaries.put(x[1], value);
                    case "n" -> nouns.computeIfAbsent(x[1], key -> new LinkedHashMap<>()).put(x[2], value);
                    case "j" -> adjectives.put(x[1], value);
                    default -> throw new AssertionError("Unexpected row");
                }
            }
        } catch (java.io.IOException e) { throw new UncheckedIOException(e); }
        if (verbs.size() < 164 || nouns.size() < 25 || adjectives.size() < 7)
            throw new AssertionError("Incomplete SQL data");
        GermanGrammar grammar = new GermanGrammar(() -> new GrammarData(verbs, auxiliaries, nouns, adjectives));
        verb(grammar, "überweisen", "ich überweise", "ich überwies", "überwiesen", "ich habe überwiesen");
        verb(grammar, "übernehmen", "ich übernehme", "ich übernahm", "übernommen", "ich habe übernommen");
        verb(grammar, "unterbrechen", "ich unterbreche", "ich unterbrach", "unterbrochen", "ich habe unterbrochen");
        verb(grammar, "widersprechen", "ich widerspreche", "ich widersprach", "widersprochen", "ich habe widersprochen");
        verb(grammar, "übernachten", "ich übernachte", "ich übernachtete", "übernachtet", "ich habe übernachtet");
        verb(grammar, "arbeiten", "ich arbeite", "ich arbeitete", "gearbeitet", "ich habe gearbeitet");
        verb(grammar, "antworten", "ich antworte", "ich antwortete", "geantwortet", "ich habe geantwortet");
        verb(grammar, "verstehen", "ich verstehe", "ich verstand", "verstanden", "ich habe verstanden");
        verb(grammar, "aufstehen", "ich stehe auf", "ich stand auf", "aufgestanden", "ich bin aufgestanden");
        verb(grammar, "umsteigen", "ich steige um", "ich stieg um", "umgestiegen", "ich bin umgestiegen");
        verb(grammar, "aufmachen", "ich mache auf", "ich machte auf", "aufgemacht", "ich habe aufgemacht");
        verb(grammar, "weisen", "ich weise", "ich wies", "gewiesen", "ich habe gewiesen");
        verb(grammar, "darstellen", "ich stelle dar", "ich stellte dar", "dargestellt", "ich habe dargestellt");
        verb(grammar, "herrschen", "ich herrsche", "ich herrschte", "geherrscht", "ich habe geherrscht");
        verb(grammar, "bereiten", "ich bereite", "ich bereitete", "bereitet", "ich habe bereitet");
        verb(grammar, "übertreiben", "ich übertreibe", "ich übertrieb", "übertrieben", "ich habe übertrieben");
        verb(grammar, "wahrnehmen", "ich nehme wahr", "ich nahm wahr", "wahrgenommen", "ich habe wahrgenommen");
        verb(grammar, "ausprobieren", "ich probiere aus", "ich probierte aus", "ausprobiert", "ich habe ausprobiert");
        verb(grammar, "zusammenbrechen", "ich breche zusammen", "ich brach zusammen", "zusammengebrochen", "ich bin zusammengebrochen");
        verb(grammar, "erfahren", "ich erfahre", "ich erfuhr", "erfahren", "ich habe erfahren");
        verb(grammar, "verzeihen", "ich verzeihe", "ich verzieh", "verziehen", "ich habe verziehen");
        verb(grammar, "betrügen", "ich betrüge", "ich betrog", "betrogen", "ich habe betrogen");
        equal("nehmen Sie wahr!", grammar.conjugate("wahrnehmen").getImperatives().get(2));
        var refl = grammar.conjugate("sich aufregen");
        equal("ich rege mich auf", refl.getSections().get("INDIKATIV").get(0).getLines().get(0));
        equal("ich werde mich aufregen", refl.getSections().get("INDIKATIV").get(2).getLines().get(0));
        var noun = grammar.declineNoun("das Herz", null);
        if (noun.getSource().contains(".yaml")) throw new AssertionError("Internal noun filename exposed");
        equal("das Herz", noun.getRows().get(0).getSingular());
        System.out.println("PASS: 22 verb cases (88 form checks), imperative, reflexive forms, noun display and source labels");
    }
}
