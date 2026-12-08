#!/usr/bin/env python3
"""Import the old grammar data into the authoritative dictionary once."""
import argparse
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'/'nd_german'))
from grammar_storage import migrate_grammar
parser = argparse.ArgumentParser()
parser.add_argument('database',type=Path)
args = parser.parse_args()
print('verbs, auxiliaries, nouns, adjectives:', migrate_grammar(args.database,ROOT/'data'))
