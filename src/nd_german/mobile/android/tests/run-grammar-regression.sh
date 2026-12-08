#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
cache="${GRADLE_USER_HOME:-$HOME/.gradle}/caches/modules-2/files-2.1"
stdlib=$(find "$cache/org.jetbrains.kotlin/kotlin-stdlib/2.3.21" -name 'kotlin-stdlib-2.3.21.jar' -print -quit)
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$(sed -n 's/^sdk.dir=//p' local.properties | head -1)}}"
classes=app/build/intermediates/built_in_kotlinc/play/compilePlayKotlin/classes
rows=$(mktemp)
trap 'rm -f "$rows"' EXIT
python3 - "$rows" <<'PY'
import sqlite3,base64,sys
db=sqlite3.connect('file:app/build/generated/ndGermanAssets/dictionary.sqlite3?mode=ro',uri=True)
with open(sys.argv[1],'w',encoding='utf-8') as out:
    for label,sql in [
        ('v','SELECT infinitive,field,position,value FROM grammar_verb_forms ORDER BY infinitive,field,position'),
        ('a','SELECT infinitive,auxiliary FROM grammar_auxiliaries'),
        ('n','SELECT noun,field,value FROM grammar_noun_forms'),
        ('j','SELECT adjective,stem FROM grammar_adjective_stems')]:
        for row in db.execute(sql):
            print(label,*row[:-1],base64.b64encode(row[-1].encode()).decode(),sep='\t',file=out)
PY
java -cp "$classes:$stdlib:$sdk/platforms/android-37.0/android.jar" tests/GrammarRegression.java "$rows"
