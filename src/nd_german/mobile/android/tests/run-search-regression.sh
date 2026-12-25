#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
cache="${GRADLE_USER_HOME:-$HOME/.gradle}/caches/modules-2/files-2.1"
stdlib=$(find "$cache/org.jetbrains.kotlin/kotlin-stdlib/2.3.21" -name 'kotlin-stdlib-2.3.21.jar' -print -quit)
rows=$(mktemp)
trap 'rm -f "$rows"' EXIT
python3 - "$rows" <<'PY'
import sqlite3,base64,sys
with sqlite3.connect('file:app/build/generated/ndGermanAssets/dictionary.sqlite3?mode=ro', uri=True) as db, open(sys.argv[1],'w',encoding='utf-8') as out:
    for row in db.execute('SELECT entry_index,raw,headword_norm,lexeme_norm,translation,role FROM entries ORDER BY entry_index'):
        print(row[0],*(base64.b64encode(value.encode()).decode() for value in row[1:]),sep='\t',file=out)
PY
for variant in debug play; do
    classes="app/build/intermediates/built_in_kotlinc/$variant/compile${variant^}Kotlin/classes"
    echo "Testing $variant"
    java -Xmx512m -cp "$classes:$stdlib" tests/SearchRegression.java "$rows"
done
