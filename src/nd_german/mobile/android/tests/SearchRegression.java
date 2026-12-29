import com.nd_german.android.data.DictionaryLanguages;
import com.nd_german.android.data.DictionaryLanguages.PreparedEntry;
import com.nd_german.android.data.DictionaryLanguages.Rank;
import com.nd_german.android.data.DictionaryLanguages.SearchIndex;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.*;
import kotlin.Unit;

class SearchRegression {
    private static String decode(String value) {
        return new String(Base64.getDecoder().decode(value), StandardCharsets.UTF_8);
    }

    private record Match(PreparedEntry entry, Rank rank) {}

    private static List<Integer> exhaustive(List<PreparedEntry> entries, String query, Set<String> scope) {
        var matches = new ArrayList<Match>();
        for (var entry : entries) {
            var rank = DictionaryLanguages.INSTANCE.rank(entry, query, scope);
            if (rank != null) matches.add(new Match(entry, rank));
        }
        matches.sort(Comparator.comparingInt((Match m) -> m.rank().getPriority())
            .thenComparingInt(m -> DictionaryLanguages.INSTANCE.exactHeadPriority(m.entry(), m.rank(), query, scope))
            .thenComparingInt(m -> query.startsWith("to ") && m.entry().getRole().equals("verb") ? 0 : 1)
            .thenComparingInt(m -> m.rank().getLength())
            .thenComparing(m -> m.entry().getHeadwordNorm())
            .thenComparingInt(m -> m.entry().getIndex()));
        return matches.stream().limit(20).map(m -> m.entry().getIndex()).toList();
    }

    public static void main(String[] args) throws Exception {
        var entries = new ArrayList<PreparedEntry>();
        long started = System.nanoTime();
        try (var lines = Files.lines(Path.of(args[0]))) {
            lines.forEach(line -> {
                String[] x = line.split("\\t", -1);
                entries.add(DictionaryLanguages.INSTANCE.prepare(Integer.parseInt(x[0]), decode(x[1]),
                    decode(x[2]), decode(x[3]), decode(x[4]), decode(x[5])));
            });
        }
        var index = new SearchIndex(entries);
        System.out.printf("Prepared %,d entries in %.1f ms%n", entries.size(), (System.nanoTime()-started)/1e6);
        if (entries.size() < 17000) throw new AssertionError("Incomplete dictionary");
        var all = Set.of("german", "english", "persian", "penglish");
        var scopes = List.of(all, Set.of("german"), Set.of("english"), Set.of("persian"), Set.of("penglish"));
        int tested = 0;
        for (String query : List.of("h", "ha", "hallo", "hello", "to go", "to run", "sehen", "backen", "leben", "das leben", "schreiben", "chen",
                                      "سلام", "خانه", "رفتن", "salam", "raftan", "zzzzzz")) {
            for (var scope : scopes) {
                long t = System.nanoTime();
                var actual = index.search(query, scope, 20, () -> Unit.INSTANCE);
                double ms = (System.nanoTime()-t)/1e6;
                var expected = exhaustive(entries, query, scope);
                if (!actual.equals(expected))
                    throw new AssertionError(query + " " + scope + ": " + actual + " != " + expected);
                if (scope.equals(all)) System.out.printf("%s: %.2f ms (%d results)%n", query, ms, actual.size());
                tested++;
            }
        }
        var leben = index.search("leben", Set.of("german"), 20, () -> Unit.INSTANCE);
        var byId = new HashMap<Integer, PreparedEntry>();
        entries.forEach(e -> byId.put(e.getIndex(), e));
        if (!byId.get(leben.get(0)).getRole().equals("verb") ||
            !byId.get(leben.get(0)).getHeadwordNorm().equals("leben"))
            throw new AssertionError("leben verb must be first");
        var grouped = DictionaryLanguages.INSTANCE.detailGroups(List.of(
            "Rektion 3 [Thema]: über etwas [Akk.]", "Bedeutung: Text verfassen",
            "Rektion: etwas [Akk.]", "Rektion 2: an jemanden [Akk.]"));
        if (!grouped.getFirst().equals(List.of("Rektion: etwas [Akk.]",
            "Rektion 2: an jemanden [Akk.]", "Rektion 3 [Thema]: über etwas [Akk.]")))
            throw new AssertionError("Rektion grouping: " + grouped);
        System.out.println("PASS: " + tested + " indexed/exhaustive multilingual ranking checks");
    }
}
